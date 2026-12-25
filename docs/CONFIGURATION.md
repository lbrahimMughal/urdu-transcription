# Configuration

The backend reads `.env` from the repository root automatically, regardless of the launch directory. Shell environment variables override `.env`. Relative paths resolve from the repository root unless they are absolute.

| Variable | Default | Meaning |
| --- | --- | --- |
| APP_ENV | development | Environment label |
| DATA_DIR | data | Local storage root |
| DATABASE_URL | empty | Uses `DATA_DIR/app.db`; optional SQLite URL |
| MAX_UPLOAD_MB | 200 | Exact uploaded-file limit in MiB; request framing allowance is 64 KiB |
| MAX_DURATION_MINUTES | 60 | Maximum inspected and decoded duration |
| MAX_PENDING_JOBS | 20 | Maximum active or queued jobs allowed |
| WHISPER_MODEL | small | tiny, base, small, medium, large-v3 |
| WHISPER_LANGUAGE | ur | Urdu; `auto` enables automatic language detection |
| WHISPER_DEVICE | auto | auto, cpu, cuda |
| WHISPER_COMPUTE_TYPE | auto | CPU auto selects int8; CUDA auto selects float16 |
| WHISPER_BEAM_SIZE | 5 | Decoding beam size |
| WHISPER_CPU_THREADS | 4 | CTranslate2 CPU thread count |
| ENABLE_VAD | true | Faster-Whisper ASR VAD filtering; silence preflight always runs |
| VAD_THRESHOLD | 0.5 | Silero speech probability threshold |
| VAD_MIN_SPEECH_MS | 250 | Minimum speech chunk duration |
| FRONTEND_ORIGIN | http://localhost:3000 | Allowed browser origin; 127.0.0.1:3000 is also allowed |
| FFMPEG_BINARY | ffmpeg | Executable name or path |
| FFPROBE_BINARY | ffprobe | Executable name or path |
| MODEL_CACHE_DIR | empty | Uses `DATA_DIR/models`; optional model cache path |

## Frontend API URL

The default API URL is `http://127.0.0.1:8001/api`. If you change the API port, create `apps/web/.env.local`:

```dotenv
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001/api
```

Restart or rebuild the frontend after you change this value.

## CPU and GPU behavior

For reliable CPU execution:

```dotenv
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

CUDA needs compatible CTranslate2 and NVIDIA runtime libraries. See the [Faster-Whisper GPU requirements](https://github.com/SYSTRAN/faster-whisper#gpu).

With `auto` device and `auto` compute type, a GPU initialization or inference failure triggers one retry on CPU with int8. Explicit CUDA or compute settings report the failure instead of being changed silently.

Each completed job records the actual device, compute type, fallback use, package versions, beam size, VAD settings, and language source.

## Language behavior

With `WHISPER_LANGUAGE=ur`, the returned language is the configured Urdu value, not an independent detection claim. Use `auto` for detection.

No postprocessing translates or transliterates English terms. Whisper can spell spoken English in Urdu script or produce imperfect code-switching output. Reviewers can correct the output in the editor.
