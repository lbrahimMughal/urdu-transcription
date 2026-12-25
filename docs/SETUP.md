# Setup guide

This guide covers detailed local setup. The tested platform is Windows 10/11 with PowerShell. The stack is cross-platform, but other platforms are not tested in this repository.

## Requirements

- Node.js 22 or newer (26.5.1 tested).
- pnpm 12.8.1. The repository pins this version.
- Python 3.11 or newer (3.11.9 tested).
- FFmpeg and ffprobe executables.
- Internet for dependency installation and the first model download. After the model is cached, transcription works offline.
- Enough RAM and disk space for the selected model. CUDA is optional; CPU with int8 is supported.

Next.js is pinned to 16.3.8. Frontend packages are locked by `pnpm-lock.yaml`. No external font download is needed; Urdu fields use Urdu Typesetting, Nirmala UI, or system fonts.

## Install dependencies

From the repository root:

```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r apps/api/requirements.lock.txt
Copy-Item .env.example .env
```

If `.env` already exists, keep it instead of copying over it. If PowerShell blocks activation, activation is optional: use `.\.venv\Scripts\python.exe` wherever this guide says `python`.

The locked Python dependencies were tested on Python 3.11 on Windows. On another Python version, if a pinned binary wheel is unavailable, install `apps/api/requirements.txt` instead.

## Install FFmpeg

Install FFmpeg with winget, then open a new PowerShell window:

```powershell
winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
ffmpeg -version
ffprobe -version
```

You can also use a Windows build from the [FFmpeg download page](https://ffmpeg.org/download.html). Extract it locally and set full paths in `.env`:

```dotenv
FFMPEG_BINARY=C:/Tools/ffmpeg/bin/ffmpeg.exe
FFPROBE_BINARY=C:/Tools/ffmpeg/bin/ffprobe.exe
```

FFmpeg binaries are not committed. A fresh clone must install or configure FFmpeg.

## Create local settings

Copy `.env.example` to `.env` if needed. The defaults use multilingual Whisper `small`, Urdu (`ur`), and automatic device and compute selection.

For reliable CPU execution, set:

```dotenv
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

All variables are documented in [CONFIGURATION.md](CONFIGURATION.md).

## Download the speech model

The API does not load Whisper at startup. On the first speech-bearing job, it downloads the model from Hugging Face if the model is not in the cache. This can take several minutes.

To download and load the default model in advance:

```powershell
.\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', download_root='data/models'); print('Whisper small loaded')"
```

Windows symlink cache warnings do not stop downloads or inference. No administrator access is needed. A loaded model is reused for later jobs.

Silence detection uses the Silero ONNX model included with Faster-Whisper. It does not require loading Whisper.

## Run the application

Terminal 1, repository root (backend):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8001
```

Terminal 2, repository root (frontend):

```powershell
pnpm dev
```

Open <http://127.0.0.1:3000>. API documentation: <http://127.0.0.1:8001/docs>. Health: <http://127.0.0.1:8001/api/health>.

Port 8001 is used because port 8000 was occupied on the original development machine. Keep the API on loopback. Do not run multiple API workers because the job queue lives inside the API process.

For a production frontend build:

```powershell
pnpm build
pnpm --filter web start
```

## Change the API port

If you change the API port, set the frontend URL in `apps/web/.env.local` and restart or rebuild the frontend:

```dotenv
NEXT_PUBLIC_API_URL=http://127.0.0.1:PORT/api
```

This frontend variable is separate from the backend `.env`. Uploads go directly from the browser to FastAPI.

## Share the project as a ZIP

See [SHARED_ZIP_SETUP.md](SHARED_ZIP_SETUP.md) for a step-by-step guide to setting up a shared source ZIP on another Windows machine.
