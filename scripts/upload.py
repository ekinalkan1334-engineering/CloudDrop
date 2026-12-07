"""CloudDrop - Sprint 1: Blob Storage'a dosya yukler ve container'i listeler."""
import os
import sys
from pathlib import Path

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient

# Azurite'nin herkese acik, sabit gelistirme anahtari.
# Microsoft dokumanlarinda yazar; gercek Azure'da ise yaramaz.
AZURITE_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;"
    "AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
)

# Gercek Azure'a gecince sadece bu ortam degiskenini ayarlayacagiz, kod degismeyecek.
CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING", AZURITE_CONNECTION_STRING)
CONTAINER_NAME = "uploads"


def main():
    if len(sys.argv) != 2:
        print("Kullanim: python scripts/upload.py <dosya_yolu>")
        sys.exit(1)

    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"Dosya bulunamadi: {path}")
        sys.exit(1)

    service = BlobServiceClient.from_connection_string(CONNECTION_STRING)
    container = service.get_container_client(CONTAINER_NAME)

    try:
        container.create_container()
        print(f"Container olusturuldu: {CONTAINER_NAME}")
    except ResourceExistsError:
        pass  # Zaten var, sorun yok.

    with path.open("rb") as f:
        container.upload_blob(name=path.name, data=f, overwrite=True)
    print(f"Yuklendi: {path.name}")

    print("\nContainer icindeki dosyalar:")
    for blob in container.list_blobs():
        print(f"  - {blob.name} ({blob.size} bayt)")


if __name__ == "__main__":
    main()
