# Urdu Transcription

A local, open-source speech-to-text application for **Urdu and Urdu-English** recordings. Upload an audio or video file, get timestamped Urdu text, correct it, and export UTF-8 TXT, SRT, or JSON.

Everything runs on your own machine. Recordings are processed locally with FFmpeg, Silero VAD, and a multilingual Faster-Whisper model. There are no cloud speech APIs, no fake transcripts, and no invented progress percentages.

## Features

- Upload recorded audio or video with validation for file type, size, and duration.
- Local background transcription with real processing stages.
- Silero speech detection skips the speech model when no speech is present.
- Urdu and embedded English text rendered with browser Unicode bidi support.
- Timestamped segment playback, editing, and correction saving.
- Original speech recognizer output is preserved separately from corrections.
- UTF-8 TXT, SRT, and JSON exports. JSON keeps both original and corrected text.
- Job history, deletion, clear failure messages, and model/runtime metadata.
- WER, CER, and real-time factor (RTF) evaluation with jiwer.

## Architecture

```text
Browser (Next.js app)
   |
   | direct fetch to local API
   v
FastAPI (127.0.0.1:8001)
   |
   | one background worker
   v
FFmpeg / ffprobe  ->  Silero ONNX VAD  ->  Faster-Whisper
   |
   v
SQLite + local files
```

The API runs one worker to limit model memory. Uploads return HTTP `202` with a job ID, and the browser polls for status. Jobs are held in the API process, so run one Uvicorn worker. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for more detail.

## Tech Stack

- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS v4
- **Backend:** FastAPI, Pydantic, SQLAlchemy, SQLite
- **Speech:** Faster-Whisper (CTranslate2), Silero VAD via ONNX
- **Media:** FFmpeg and ffprobe
- **Evaluation:** jiwer
- **Tests:** pytest, Playwright

## Quick Start

The tested setup is Windows 10/11 with PowerShell. For FFmpeg, GPU, and model details, see [docs/SETUP.md](docs/SETUP.md).

### Requirements

- Windows 10/11 with PowerShell (the tested platform)
- Node.js 22 or newer and pnpm 12.8.1
- Python 3.11 or newer
- FFmpeg and ffprobe on `PATH`, or full paths in `.env`
- Internet access for dependency installation and the first speech model download

### Install

From the repository root:

```powershell
git clone https://github.com/lbrahimMughal/urdu-transcription.git
cd urdu-transcription
pnpm install
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.lock.txt
Copy-Item .env.example .env
```

If FFmpeg is not on `PATH`, set `FFMPEG_BINARY` and `FFPROBE_BINARY` in `.env`. If `requirements.lock.txt` does not install on your Python version, use `apps/api/requirements.txt`.

### Run

Terminal 1, repository root (backend):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8001
```

Terminal 2, repository root (frontend):

```powershell
pnpm dev
```

Open <http://127.0.0.1:3000>. API docs: <http://127.0.0.1:8001/docs>. Health check: <http://127.0.0.1:8001/api/health>.

The first recording with speech downloads the Whisper model from Hugging Face. Later runs reuse the local cache and can work offline. Recordings are never sent to Hugging Face.

## Usage

1. Upload a supported audio or video file on the dashboard.
2. Watch the real processing stages until the job completes.
3. Open the job to view, play, and edit timestamped segments.
4. Save corrections. The original recognizer text stays available.
5. Export TXT, SRT, or JSON.
6. Optionally open Evaluation to calculate WER and CER against a human-reviewed reference.

Supported files: WAV, MP3, M4A, MP4, MOV, WEBM, OGG, FLAC, AAC. A readable audio track is required.

## Testing

Backend tests, from the repository root:

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Frontend checks:

```powershell
pnpm lint
pnpm build
pnpm typecheck
```

Optional browser tests need a running frontend and installed Google Chrome:

```powershell
pnpm test:e2e
```

See [docs/TESTING.md](docs/TESTING.md) for real audio verification and the full demonstration procedure.

## Project Structure

```text
apps/web/                 Next.js dashboard, upload, editor, evaluation
  app/                    Routes and pages
  components/             UI components
  lib/                    Typed API client and helpers
  types/                  API contracts
  tests/                  Playwright workflow tests
apps/api/                 FastAPI backend
  app/api/                Health, jobs, exports, evaluation routes
  app/core/               Settings, limits, errors, logging
  app/db/                 SQLAlchemy models and sessions
  app/services/           Storage, audio, jobs, transcription, exports, metrics
  app/transcription/      Engine boundary and Faster-Whisper engine
  app/exports/            Timestamp formatters
  tests/                  API, worker, utility, and real audio tests
data/                     Local database, uploads, processed audio, model cache (ignored)
scripts/                  Silence generator and runtime verification
docs/                     Setup, configuration, API, testing, and privacy docs
```

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before you open a pull request. In short:

- Open an issue to discuss large changes first.
- Keep changes focused and follow the existing project structure.
- Run the backend tests and frontend lint, build, and typecheck.
- Never commit private recordings, transcripts, model files, or `.env`.

Good first areas: non-Windows setup instructions, mixed Urdu-English evaluation samples, better editor accessibility, and new transcription engines behind the existing `TranscriptionEngine` protocol.

## Documentation

- [Setup guide](docs/SETUP.md)
- [Configuration](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Testing and demonstration](docs/TESTING.md)
- [Known limitations](docs/LIMITATIONS.md)
- [Privacy and local storage](docs/PRIVACY.md)
- [Delivery report](docs/DELIVERY.md)
- [Contributing](CONTRIBUTING.md)

## Privacy

Recordings, transcripts, and the SQLite database stay in the local `data/` directory and are ignored by Git. The app has no authentication and is intended for loopback use on a trusted machine. See [docs/PRIVACY.md](docs/PRIVACY.md).

## Limitations

Accuracy depends on audio quality and model size. Timestamps are segment-level estimates. There is no live transcription, speaker diarization, translation, authentication, or cloud deployment. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for the full list.

## License

Licensed under the [Apache License 2.0](LICENSE).
