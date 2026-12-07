"""CloudDrop: Blob Storage'a dosya yukler ve isleme kuyruguna mesaj birakir."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient
from azure.storage.queue import QueueClient, TextBase64EncodePolicy

# Azurite'nin herkese acik, sabit gelistirme anahtari.
# Microsoft dokumanlarinda yazar; gercek Azure'da ise yaramaz.
AZURITE_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;"
    "AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
    "QueueEndpoint=http://127.0.0.1:10001/devstoreaccount1;"
    "TableEndpoint=http://127.0.0.1:10002/devstoreaccount1;"
)

# Gercek Azure'a gecince sadece bu ortam degiskenini ayarlayacagiz, kod degismeyecek.
CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING", AZURITE_CONNECTION_STRING)
CONTAINER_NAME = "uploads"
QUEUE_NAME = "uploads-queue"


def get_queue():
    # Azure Functions kuyruk mesajlarini Base64 bekler, o yuzden bu sekilde kodluyoruz.
    queue = QueueClient.from_connection_string(
        CONNECTION_STRING, QUEUE_NAME, message_encode_policy=TextBase64EncodePolicy()
    )
    try:
        queue.create_queue()
    except ResourceExistsError:
        pass
    return queue


def main():
    if len(sys.argv) != 2:
        print("Kullanim: python scripts/upload.py <dosya_yolu>")
        sys.exit(1)

    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"Dosya bulunamadi: {path}")
        sys.exit(1)

    # 1) Dosyayi Blob Storage'a yukle
    service = BlobServiceClient.from_connection_string(CONNECTION_STRING)
    container = service.get_container_client(CONTAINER_NAME)
    try:
        container.create_container()
        print(f"Container olusturuldu: {CONTAINER_NAME}")
    except ResourceExistsError:
        pass

    with path.open("rb") as f:
        container.upload_blob(name=path.name, data=f, overwrite=True)
    print(f"Yuklendi: {path.name}")

    # 2) Isleme kuyruguna "yeni dosya geldi" mesaji birak
    message = {
        "container": CONTAINER_NAME,
        "blob": path.name,
        "size": path.stat().st_size,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    get_queue().send_message(json.dumps(message))
    print(f"Kuyruga mesaj birakildi: {QUEUE_NAME}")


if __name__ == "__main__":
    main()
