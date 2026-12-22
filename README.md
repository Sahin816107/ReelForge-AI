# ReelForge AI

ReelForge turns a long recording into editable clips on your machine. Upload a video or choose one of the four included narrated photo essays. The worker builds a proxy, finds highlights, generates preview MP4s, and renders exports from your original media. You can also skip highlight selection and edit the whole recording.

**Release scope** — This is a local-first full-stack build. See [test results](docs/Verification.md) for executed tests, provider boundaries and known limitations. Keep local mode on your computer. It grants guest Pro access and includes development billing.

## First run

On Windows, install **Python 3.12 x64** with the Python launcher and **FFmpeg** with FFprobe, libass and libx264 on PATH. Extract the entire ZIP into a writable directory. Double-click **Start-ReelForge.cmd**. The script uses its own folder even if you extract inside another folder or the path includes spaces. It creates a virtual environment, prepares local settings, installs the Python packages and caches the default models. It starts the API, compiled frontend and worker together. Leave the console open.

- [Detailed Windows instructions and troubleshooting](docs/Windows.md)
- [বাংলায় ব্যবহার ও কোডের ব্যাখ্যা](docs/ReelForge-Bangla.md)
- [Design, algorithms, environment variables and deployment notes](docs/Architecture.md)
- [API guide](docs/API.md) and [OpenAPI schema](docs/openapi.json)

On Linux, use Python 3.12 with venv and install FFmpeg with FFprobe, libass, libx264, libx265, libvpx, libopus and AAC. Use a recent build comparable to FFmpeg 7.1. On Debian also install libgomp1 and DejaVu fonts. Run from this directory.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/configure.py
.venv/bin/python scripts/models.py
.venv/bin/python server.py
```

Open [the studio](http://127.0.0.1:8000) and [Swagger](http://127.0.0.1:8000/docs). The local account is tied to an HTTP-only browser cookie. Use the same browser and hostname. Register before uploading if you need an account with a password across sessions. Signing in to a different account does not transfer a guest's projects. Use a distinct email under Profile → Create separate account. New registered accounts start on Free. In development, select **Plans & billing → Test Pro** for higher export resolutions at no charge.

The UI is prebuilt. Node.js is only for frontend work. The first setup needs internet access for packages and models. Without a model cache, choose **Skip speech recognition** to use image, audio and scene analysis and enter captions yourself. Set OFFLINE=1 after caching models to avoid model lookups. Disconnect external providers too if you need entirely offline processing.

## Try the complete workflow

1. Choose **The art of conversation** on Home. Set English and a 15-second target. The slides are AI-created illustrations with synthetic narration. These samples exercise the same worker as uploaded videos.
2. Select **Generate reels**. The gallery opens when the queue finishes. A target length is approximate. The engine prefers speech and scene boundaries and can return fewer clips than the maximum.
3. Open a reel, scrub the waveform and press **S** to split. Edit a caption, choose a style and move the caption in the preview. Use Ctrl+Z to undo or Ctrl+Shift+Z to redo. Press Space to play. The left and right arrows step through the 24 fps proxy.
4. Select **Proof** to render the current edit at preview resolution. This updates the gallery preview. Autosave stores the timeline separately from the previous preview file.
5. Use **Export** to render at full resolution and download from **Exports**. Batch export is available on Pro. The ZIP action downloads all completed exports in the account. Deleting a reel also removes its related exports.

## Hardware and storage

For short clips, start with a 64-bit machine, a recent CPU with AVX2, 8 GB RAM and several GB of free disk. 16–32 GB and SSD storage are preferable for 4K, multiple inputs and larger speech models. These are practical starting estimates. Encoding time and memory depend on frame rate, resolution, number of simultaneous decoders and filters. Test a short section first. Keep several times your source size available for proxies, temporary chunks and ZIPs. A low-resolution source can be resized to 4K but cannot regain missing detail.

Local mode uses SQLite with a durable job table and filesystem storage. One worker is the default. Limit worker count and threads on small systems. Change MAX_BYTES to reduce the per-file limit. The default accepts up to 10 GiB subject to available disk and infrastructure. Video duration is limited to 8 hours. Set RETENTION_DAYS to schedule inactive project deletion. Zero disables it.

## Docker Compose

Install Docker with Compose v2. From the project folder run the following. The first command uses only the Python standard library. On Windows use `py -3.12` in place of `python`.

```bash
python scripts/configure.py
docker compose up --build -d
docker compose exec worker python scripts/models.py
docker compose logs -f worker
```

Open [the local site](http://127.0.0.1:8000). Compose uses PostgreSQL, Redis, Nginx and separate API and worker containers. Media and model caches are in named volumes. Stop with `docker compose down`. Keep your generated .env and the volumes. A new database password in .env will not change the password in an existing PostgreSQL volume. Stop a native server using port 8000 before starting Compose.

## Source and tests

| Folder | Purpose |
| --- | --- |
| frontend/src | React, TypeScript, Framer Motion, custom CSS and Lucide icons |
| frontend/public | Compiled UI, Inter font, four covers, logo and 16 styles |
| backend | FastAPI, account and billing routes, repository functions and validated timeline models |
| ai-engine | Speech, vision, time windows, embeddings and copy generation |
| video-engine | FFprobe, FFmpeg graphs, subtitles and font fallbacks |
| workers | Durable queue supervisor and per-job processing |
| database | Idempotent database migration and indexes |
| storage | Local private data created at runtime |
| scripts | Setup, model caching, Nginx and optional sample rebuild |
| tests | API integration, software render matrix, browser and offline billing tests |

```bash
cd frontend
npm ci
npm run check
npm run build
cd ..
python -m tests.integration
python -m tests.effects
python -m tests.billing
```

Use the activated Python 3.12 environment. See the verification guide for optional PostgreSQL and Playwright runs. Never point the tests at a live database or billing provider.

## Before a public deployment

Use a separate server configuration and HTTPS, a verified admin email, real SMTP, restricted storage, backups, monitoring, admission limits and a hardened ingestion sandbox. Replace all development settings. Configure and test OAuth, billing events, cancellation, privacy notices, legal terms and retention for your jurisdiction. This package does not include production credentials, a public endpoint, a security review or legal approval.
