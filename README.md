# CloudDrop ☁️

Event-driven serverless file processing pipeline on **Azure**.
Developed locally with the **Azurite** emulator, then deployed to Azure with **Terraform**.

## Architecture (target)

```
User upload
    ↓
Blob Storage  ──event──▶  Queue Storage  ──trigger──▶  Azure Function
                                                         │  (thumbnail + metadata)
                                                         ▼
                                                   Table Storage
                                                         ↑
User  ◀── SAS download link ◀── HTTP API (Azure Functions)
```

| Concern | Azure service |
|---|---|
| File storage | Blob Storage |
| Decoupling / buffering | Queue Storage |
| Compute (serverless) | Azure Functions |
| Metadata | Table Storage |
| Secure sharing | SAS tokens |
| Access control | Managed Identity + RBAC |
| Monitoring | Application Insights |
| Infrastructure as Code | Terraform |

## Roadmap

- [x] **Sprint 1 – Storage basics:** Azurite with Docker Compose, blob upload, time-limited read-only SAS links
- [ ] **Sprint 2 – Event flow:** queue message on upload, Azure Function generates thumbnails, metadata in Table Storage
- [ ] **Sprint 3 – API:** HTTP-triggered Functions to list files and issue upload/download SAS links
- [ ] **Sprint 4 – Reliability & security:** poison queue for failed files, least-privilege access
- [ ] **Sprint 5 – CI/CD:** GitHub Actions running tests against Azurite on every PR
- [ ] **Sprint 6 – Real Azure:** Terraform deployment, cost alerts, Application Insights

## Quick start (Sprint 1)

Requirements: Docker, Python 3.10+

```bash
# 1. Start the local Azure Storage emulator
docker compose up -d

# 2. Python environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Upload a file
echo "Hello CloudDrop!" > test.txt
python scripts/upload.py test.txt

# 4. Create a 15-minute read-only link
python scripts/share.py test.txt
curl "<link from step 4>"
```

Requesting the blob **without** the SAS link returns `AuthorizationFailure`: the container is private.

> The connection string in `scripts/upload.py` is Azurite's public development key.
> For real Azure, set `AZURE_STORAGE_CONNECTION_STRING`; no code changes needed.

## License

MIT
