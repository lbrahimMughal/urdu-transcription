# Architecture

```text
Browser
   |
Next.js App Router / TypeScript / Tailwind
   | direct fetch to local API
FastAPI (127.0.0.1:8001)
   |
Job service / one background worker
   |
Audio processing
   |--- ffprobe: inspect audio tracks and duration
   |--- FFmpeg: mono 16 kHz PCM WAV
   |--- Silero ONNX VAD: speech preflight
   |
Faster-Whisper (cached, lazy-loaded multilingual model)
   |
SQLAlchemy / SQLite + local files
```

## Key behavior

- One worker serializes inference to limit model memory.
- Upload requests return HTTP `202` with a job ID. The browser polls the API.
- Queued jobs live in the API process, not a distributed queue.
- An API restart marks unfinished jobs failed with an explanation.
- Run one Uvicorn worker.
- The engine protocol lets future engines replace Faster-Whisper without changing routes.

## Backend layout

- `app/api/`: health, jobs, exports, evaluation routes.
- `app/core/`: settings, upload limits, errors, JSON logging.
- `app/db/`: SQLAlchemy models and SQLite sessions.
- `app/services/`: storage, audio, jobs, transcription, exports, metrics.
- `app/transcription/`: typed engine boundary and real Faster-Whisper engine.
- `app/exports/`: timestamp formatters.

## Frontend layout

- `app/`: dashboard, upload, job editor, evaluation routes.
- `components/`: upload, audio player, editor, progress, metadata, exports.
- `lib/`: typed API client and format helpers.
- `types/`: API contracts.
- `tests/`: real browser workflow checks.
