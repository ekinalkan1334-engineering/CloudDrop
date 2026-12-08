# CloudDrop ☁️

![CI](https://github.com/ekinalkan1334-engineering/CloudDrop/actions/workflows/ci.yml/badge.svg)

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
- [x] **Sprint 2 – Event flow:** queue message on upload, Azure Function generates thumbnails, metadata in Table Storage
- [x] **Sprint 3 – API:** HTTP-triggered Functions to list files and issue upload/download SAS links
- [ ] **Sprint 4 – Reliability & security:** poison queue for failed files, least-privilege access
- [x] **Sprint 5 – CI/CD:** GitHub Actions runs unit tests and builds the Function image on every PR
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

## Event flow (Sprint 2)

```bash
docker compose up -d --build        # Azurite + Azure Function (Python 3.12)
python scripts/upload.py photo.jpg
python scripts/list_files.py        # photo.jpg: processed | ... | thumbnail: thumbnails/photo.jpg
python scripts/share.py photo.jpg thumbnails
docker compose logs -f processor    # watch the Function react
```

- Uploading a file drops a message on `uploads-queue`. The queue-triggered Function downloads the blob,
  creates a 200x200 JPEG thumbnail in `thumbnails/` and upserts metadata into the `files` table.
- Non-image files are recorded as `skipped` instead of failing the pipeline.
- **Local vs. Azure:** Azurite has no Event Grid, so locally `upload.py` enqueues the message.
  On Azure, a *Blob Created* event via Event Grid will do this (Sprint 6).
- The Function runs in the official `azure-functions/python:4-python3.12` image,
  so no local Functions Core Tools install is needed.

## HTTP API (Sprint 3)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/files` | List processed files from Table Storage |
| `GET` | `/api/files/{name}/link` | 15-minute read-only SAS link (`?thumbnail=true` for the thumbnail) |
| `POST` | `/api/files/{name}` | Upload a file (raw body, max 10 MB) and enqueue it → `202 Accepted` |

```bash
curl -X POST --data-binary @photo.jpg http://localhost:7071/api/files/photo.jpg
curl http://localhost:7071/api/files
curl "http://localhost:7071/api/files/photo.jpg/link?thumbnail=true"
```

- The upload endpoint writes to the queue with a Functions **queue output binding**, no extra SDK code.
- Empty uploads return `400`, files over 10 MB return `413`, unknown files return `404`.
- Endpoints are anonymous for local development; authentication is planned for Sprint 4.

## License

MIT
