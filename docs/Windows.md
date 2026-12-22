# Windows 10/11 installation

## Quick start

Extract the ZIP first. Do not open the program from inside Explorer's compressed-folder view. You should see Start-ReelForge.cmd, server.py, frontend, backend, requirements.txt and docs in one folder. A folder under Documents or Downloads is fine.

Open PowerShell and install the prerequisites if needed. Python 3.12 can coexist with Python 3.15. Select the 3.12 interpreter explicitly so native AI packages use compatible wheels.

```powershell
winget install --id Python.Python.3.12 -e
winget install --id Gyan.FFmpeg -e
```

Close and reopen PowerShell. Confirm the programs are available.

```powershell
py -3.12 --version
ffmpeg -version
ffprobe -version
ffmpeg -hide_banner -filters | Select-String ' ass | subtitles | grayworld '
ffmpeg -hide_banner -encoders | Select-String 'libx264|libx265|libvpx-vp9'
```

Double-click **Start-ReelForge.cmd**. The first start can take several minutes while packages and model files download. Keep the terminal open. If the browser opens before startup, refresh [the dashboard](http://127.0.0.1:8000). Stop with Ctrl+C in the terminal. On subsequent starts, the launcher reuses .venv and your local database.

## Manual setup or recovery

If the terminal says it cannot open server.py, open PowerShell in the **extracted** folder. The following also finds a nested project directory. Check the displayed path before proceeding.

```powershell
Get-ChildItem -Recurse -Filter Start-ReelForge.cmd
$launcher = Get-ChildItem -Recurse -Filter Start-ReelForge.cmd | Select-Object -First 1
Set-Location -LiteralPath $launcher.DirectoryName
Get-Item .\server.py
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\scripts\configure.py
.\.venv\Scripts\python.exe .\scripts\models.py
.\.venv\Scripts\python.exe -m backend.core
.\.venv\Scripts\python.exe server.py --open
```

The commands call the environment's Python directly. There is no need to change PowerShell's execution policy. Stop the server before changing .env. Keep it private. The configure script generates a random signing key and a separate Compose database password. The database migration also runs on startup.

## Development with separate terminals

Use this mode only after stopping the all-in-one server. From the same root, start the web server in one window and the worker in another.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

```powershell
.\.venv\Scripts\python.exe -m workers.run
```

To change the frontend, install Node.js LTS and reopen PowerShell. A bundled frontend already ships in the ZIP. After editing, rebuild it and refresh the dashboard.

```powershell
winget install --id OpenJS.NodeJS.LTS -e
node --version
Set-Location frontend
npm.cmd ci
npm.cmd run check
npm.cmd run build
npm.cmd run dev
```

The final command watches TypeScript and CSS and rebuilds the files served by FastAPI. It does not start another HTTP server.

## PostgreSQL, Redis and Docker

SQLite needs no setup. For a containerized database and Redis, install Docker Desktop with the WSL 2 backend and switch to Linux containers. Allow sufficient memory for the worker. Open PowerShell at the project root.

```powershell
py -3.12 scripts\configure.py
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose exec worker python scripts/models.py
docker compose logs -f api worker
```

Compose provisions PostgreSQL 16 with the studio database and Redis 7. The database port stays inside the private container network. The browser uses [port 8000](http://127.0.0.1:8000). API and worker apply migrations automatically. Native SQLite projects and Docker projects use separate stores.

For an existing PostgreSQL service, create a dedicated non-superuser role with a strong password and an empty database it owns. For example, run the following in a local administrative psql session. The password prompt avoids putting a real password in this file.

```sql
CREATE ROLE reelforge LOGIN;
\password reelforge
CREATE DATABASE reelforge OWNER reelforge;
```

Set DATABASE_URL in .env to a PostgreSQL connection string for that role. URL-encode any reserved characters. Set REDIS_URL only if you have Redis. Run the migration command above, then start the server and worker with the same environment and media directory. Back up the database and media together.

## CPU, GPU and models

- Default CPU settings use WHISPER_DEVICE=cpu, WHISPER_MODEL=tiny, THREADS=4, WORKERS=1 and NVENC=0. Try THREADS=2 on a slow laptop. Lower the resolution or render shorter clips if memory is tight.
- For Bengali or Hindi speech, choose the language in the upload dialog. Try WHISPER_MODEL=small for more capacity. Cache the new model by rerunning scripts/models.py. Avoid English-only weights such as tiny.en for Bengali.
- MiniLM runs on English speech when SEMANTICS=1. Set SEMANTICS=0 to use lexical, scene and acoustic ranking alone. Set OFFLINE=1 only after caching your chosen models. Keep OFFLINE=0 while troubleshooting downloads.
- For a compatible NVIDIA installation, check `nvidia-smi` and `ffmpeg -hide_banner -encoders | Select-String nvenc`. Match CUDA and cuDNN to the installed CTranslate2 build using the [Faster-Whisper guide](https://github.com/SYSTRAN/faster-whisper). Set WHISPER_DEVICE=cuda and rerun scripts/models.py to test the model. Set NVENC=1 to attempt accelerated H.264 and HEVC encoding. A failed hardware encode falls back to software. If speech fails, choose cpu explicitly and regenerate. The supplied Docker image uses CPU defaults.

## Common problems

| Symptom | Action |
| --- | --- |
| Python is installed but py -3.12 fails | Use the x64 installer with the launcher enabled. Check `py -0p`. |
| FFmpeg unavailable | Reopen the terminal after installation. Check `Get-Command ffmpeg, ffprobe`. Put the directory containing both executables on PATH. |
| Stuck in Waiting for worker | Start the worker, check its terminal and confirm both processes share the same database and STORAGE value. |
| No captions | Check the source audio, language and worker log. Run scripts/models.py again. Install the Microsoft Visual C++ 2015–2022 x64 runtime if a native DLL is missing. Use the caption editor for corrections. |
| Bengali letters display as boxes | Use Noto Sans Bengali or Noto Sans Devanagari in the caption settings. Bundled font files are loaded during rendering. Inspect Proof. |
| Port already in use | Stop the old server or change PORT and PUBLIC_URL together in .env. Compose has its own port mapping. |
| Interrupted upload | Return to the same browser and account, then pick the same unmodified file. The server returns the saved byte offset. |
| Playback fails in one browser | Check the H.264 proxy in Edge or Chrome. Export H.264 MP4 for broad compatibility. Some HEVC source files only play through the proxy. |
| ZIP download fails | Free disk space on the server. The archive is built on disk before download. |
| Password email not received | Local mode prints the link in the API terminal unless SMTP is configured. The link expires after 30 minutes. Never share it. |
| Admin missing | Set ADMIN_EMAIL to the lowercase email address, restart, register and verify that email. A local guest never gains admin automatically. |
