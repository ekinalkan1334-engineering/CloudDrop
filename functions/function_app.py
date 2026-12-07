"""CloudDrop: uploads-queue'ya dusen her dosyayi isler (thumbnail + metadata)."""
import io
import json
import logging
import os
from datetime import datetime, timezone

import azure.functions as func
from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableServiceClient
from azure.storage.blob import BlobServiceClient, ContentSettings
from PIL import Image, UnidentifiedImageError

app = func.FunctionApp()
logging.getLogger("azure").setLevel(logging.WARNING)

THUMBNAIL_CONTAINER = "thumbnails"
TABLE_NAME = "files"
THUMBNAIL_SIZE = (200, 200)


def make_thumbnail(data: bytes) -> bytes:
    """Resmi en fazla 200x200 olacak sekilde kucultur, JPEG olarak dondurur."""
    with Image.open(io.BytesIO(data)) as img:
        img = img.convert("RGB")
        img.thumbnail(THUMBNAIL_SIZE)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85)
        return out.getvalue()


@app.queue_trigger(arg_name="msg", queue_name="uploads-queue", connection="AzureWebJobsStorage")
def process_upload(msg: func.QueueMessage) -> None:
    data = json.loads(msg.get_body().decode("utf-8"))
    blob_name = data["blob"]
    logging.info("Yeni dosya geldi: %s (%s bayt)", blob_name, data["size"])

    conn = os.environ["AzureWebJobsStorage"]
    blobs = BlobServiceClient.from_connection_string(conn)
    original = blobs.get_blob_client(data["container"], blob_name).download_blob().readall()

    entity = {
        "PartitionKey": data["container"],
        "RowKey": blob_name,
        "size": data["size"],
        "uploaded_at": data["uploaded_at"],
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        thumbnail = make_thumbnail(original)
    except UnidentifiedImageError:
        entity["status"] = "skipped"
        logging.info("Resim degil, thumbnail uretilmedi: %s", blob_name)
    else:
        thumbs = blobs.get_container_client(THUMBNAIL_CONTAINER)
        try:
            thumbs.create_container()
        except ResourceExistsError:
            pass
        thumbs.upload_blob(
            blob_name,
            thumbnail,
            overwrite=True,
            content_settings=ContentSettings(content_type="image/jpeg"),
        )
        entity["status"] = "processed"
        entity["thumbnail"] = f"{THUMBNAIL_CONTAINER}/{blob_name}"
        logging.info("Thumbnail uretildi: %s (%s bayt)", blob_name, len(thumbnail))

    table = TableServiceClient.from_connection_string(conn).create_table_if_not_exists(TABLE_NAME)
    table.upsert_entity(entity)
    logging.info("Tabloya yazildi: %s -> %s", blob_name, entity["status"])


@app.route(route="files", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def list_files(req: func.HttpRequest) -> func.HttpResponse:
    """GET /api/files: islenen dosyalarin listesini JSON olarak dondurur."""
    conn = os.environ["AzureWebJobsStorage"]
    table = TableServiceClient.from_connection_string(conn).create_table_if_not_exists(TABLE_NAME)
    files = [
        {
            "name": e["RowKey"],
            "size": e["size"],
            "status": e["status"],
            "thumbnail": e.get("thumbnail"),
            "uploaded_at": e["uploaded_at"],
        }
        for e in table.list_entities()
    ]
    return func.HttpResponse(
        json.dumps(files, ensure_ascii=False, indent=2), mimetype="application/json"
    )
