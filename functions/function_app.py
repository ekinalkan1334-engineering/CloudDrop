"""CloudDrop: uploads-queue'ya dusen her dosyayi isler (thumbnail + metadata)."""
import io
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import azure.functions as func
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
)
from azure.storage.queue import QueueClient
from PIL import Image, UnidentifiedImageError

from metrics import render_metrics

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


LINK_MINUTES = 15


@app.route(route="files/{name}/link", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def file_link(req: func.HttpRequest) -> func.HttpResponse:
    """GET /api/files/{name}/link[?thumbnail=true]: 15 dakikalik, sadece-okuma link."""
    name = req.route_params["name"]
    container = THUMBNAIL_CONTAINER if req.params.get("thumbnail") == "true" else "uploads"

    blobs = BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])
    if not blobs.get_blob_client(container, name).exists():
        return func.HttpResponse(
            json.dumps({"error": f"{container}/{name} bulunamadi"}),
            status_code=404,
            mimetype="application/json",
        )

    expires = datetime.now(timezone.utc) + timedelta(minutes=LINK_MINUTES)
    sas = generate_blob_sas(
        account_name=blobs.account_name,
        container_name=container,
        blob_name=name,
        account_key=blobs.credential.account_key,
        permission=BlobSasPermissions(read=True),
        expiry=expires,
    )
    base = os.environ.get("PUBLIC_BLOB_ENDPOINT", blobs.url.rstrip("/"))
    body = {
        "name": name,
        "container": container,
        "url": f"{base}/{container}/{quote(name)}?{sas}",
        "expires_at": expires.isoformat(),
    }
    return func.HttpResponse(json.dumps(body, indent=2), mimetype="application/json")


MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def _json(body: dict, status: int) -> func.HttpResponse:
    return func.HttpResponse(json.dumps(body, indent=2), status_code=status, mimetype="application/json")


@app.route(route="files/{name}", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
@app.queue_output(arg_name="outmsg", queue_name="uploads-queue", connection="AzureWebJobsStorage")
def upload_file(req: func.HttpRequest, outmsg: func.Out[str]) -> func.HttpResponse:
    """POST /api/files/{name}: dosyayi yukler ve isleme kuyruguna mesaj birakir."""
    name = req.route_params["name"]
    data = req.get_body()

    if not data:
        return _json({"error": "Dosya bos"}, 400)
    if len(data) > MAX_UPLOAD_BYTES:
        return _json({"error": "Dosya 10 MB'tan buyuk olamaz"}, 413)

    blobs = BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])
    container = blobs.get_container_client("uploads")
    try:
        container.create_container()
    except ResourceExistsError:
        pass
    container.upload_blob(name, data, overwrite=True)

    outmsg.set(json.dumps({
        "container": "uploads",
        "blob": name,
        "size": len(data),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }))
    logging.info("API ile yuklendi: %s (%s bayt)", name, len(data))
    return _json({"name": name, "size": len(data), "status": "queued"}, 202)


def _queue_length(conn: str, name: str) -> int:
    try:
        props = QueueClient.from_connection_string(conn, name).get_queue_properties()
        return props.approximate_message_count
    except ResourceNotFoundError:
        return 0


@app.route(route="metrics", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def metrics(req: func.HttpRequest) -> func.HttpResponse:
    """GET /api/metrics: Prometheus icin sayilar."""
    conn = os.environ["AzureWebJobsStorage"]
    counts = {"processed": 0, "skipped": 0}
    total_bytes = 0
    try:
        table = TableServiceClient.from_connection_string(conn).get_table_client(TABLE_NAME)
        for e in table.list_entities(select=["status", "size"]):
            status = e.get("status") or "unknown"
            counts[status] = counts.get(status, 0) + 1
            total_bytes += int(e.get("size") or 0)
    except ResourceNotFoundError:
        pass

    body = render_metrics(
        counts,
        total_bytes,
        _queue_length(conn, "uploads-queue"),
        _queue_length(conn, "uploads-queue-poison"),
    )
    return func.HttpResponse(body, headers={"Content-Type": "text/plain; version=0.0.4; charset=utf-8"})
