"""CloudDrop - Sprint 1: Bir blob icin sureli, sadece-okuma SAS linki uretir."""
import sys
from datetime import datetime, timedelta, timezone

from azure.storage.blob import BlobSasPermissions, BlobServiceClient, generate_blob_sas

from upload import CONNECTION_STRING, CONTAINER_NAME

LINK_SURESI_DAKIKA = 15


def main():
    if len(sys.argv) != 2:
        print("Kullanim: python scripts/share.py <blob_adi>")
        sys.exit(1)

    blob_name = sys.argv[1]
    service = BlobServiceClient.from_connection_string(CONNECTION_STRING)
    blob = service.get_blob_client(CONTAINER_NAME, blob_name)

    if not blob.exists():
        print(f"Blob bulunamadi: {blob_name}")
        sys.exit(1)

    sas = generate_blob_sas(
        account_name=service.account_name,
        container_name=CONTAINER_NAME,
        blob_name=blob_name,
        account_key=service.credential.account_key,
        permission=BlobSasPermissions(read=True),
        expiry=datetime.now(timezone.utc) + timedelta(minutes=LINK_SURESI_DAKIKA),
    )

    print(f"{LINK_SURESI_DAKIKA} dakika gecerli, sadece-okuma link:")
    print(f"{blob.url}?{sas}")


if __name__ == "__main__":
    main()
