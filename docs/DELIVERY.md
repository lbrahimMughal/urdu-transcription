# Prototype delivery report

## Implemented

Real local audio/video upload, bounded multipart processing, safe UUID storage, media validation, FFmpeg extraction/normalization, real Silero speech preflight, cached multilingual Faster-Whisper inference, ordered segment timestamps, SQLite persistence, stage polling, clear errors, silence state, job history/deletion, native audio playback with segment seeking/pause, editable corrections, preserved original ASR output, explicit save feedback, UTF-8 TXT/SRT/JSON exports, model/runtime metadata, WER/CER/RTF evaluation, responsive Urdu/mixed-script UI, tests, and Windows setup documentation.

Production has no ASR test double, hard-coded transcript, fake processing delay, invented percentage, cloud speech API, or placeholder core functionality. Unit-test doubles are restricted to `apps/api/tests/`.

## Architecture

Next.js 16.3.8 App Router, strict TypeScript, Tailwind v4, modular client components. Browser calls loopback FastAPI directly. FastAPI uses Pydantic validation, SQLAlchemy, SQLite, and one ThreadPoolExecutor worker. Dedicated services handle storage, FFmpeg/ffprobe, Silero, transcription, exports, and metrics. `TranscriptionEngine` is a typed protocol; `FasterWhisperEngine` is the real implementation. Database tables initialize automatically. Pending jobs become failed after API restart; this prototype is not a persistent distributed queue.

## Repository structure

Important directories: `apps/web/app`, `apps/web/components`, `apps/web/lib`, `apps/web/types`, `apps/web/tests`; `apps/api/app/{api,core,db,schemas,services,transcription,exports}`, `apps/api/tests`; `scripts`; `docs`; ignored local `data` and `.tools`. Setup is documented in `README.md` and `.env.example`. Python dependencies and frontend packages have reproducible lockfiles.

## Launch commands

From `E:\Projects\prototype2`, separate PowerShell terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8001
```

```powershell
pnpm dev
```

Application: <http://127.0.0.1:3000>. API docs: <http://127.0.0.1:8001/docs>. Both were started and exercised on this machine. Port 8000 belongs to another application and was preserved. FFmpeg is configured in the ignored local `.env`; binaries and Whisper weights are already downloaded locally.

## Testing

Commands:

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
pnpm test:e2e
pnpm lint
pnpm typecheck
pnpm build
.\.venv\Scripts\python.exe -m pip check
```

Observed before final handoff: **58 backend tests pass, zero skipped**, including real FFmpeg extraction tests and real Silero silence inference; **all three browser workflow tests pass without skips**; ESLint, TypeScript, production build, and pip dependency consistency checks pass. Starlette emits one TestClient deprecation warning concerning httpx; no test failure results.

Real runtime checks uploaded one licensed native Urdu FLEURS recording and MP3/MP4 copies made from that recording. No mock model was used:

| Input | Decoded duration | Pipeline runtime | Segments | Actual device |
| --- | --- | --- | --- | --- |
| WAV | 12.24 s | 8.544 s | 2 | CPU / int8 |
| MP3 | 12.24 s | 4.693 s | 2 | CPU / int8 |
| MP4 with video | 12.24 s | 4.630 s | 2 | CPU / int8 |

The first API speech job includes GPU attempt and CPU fallback; following jobs reused the CPU model. These timings are observations for this single recording, not performance guarantees. Silent WAV produced zero transcript segments and bypassed Whisper. The API verification checked playback byte ranges, timestamp ordering/bounds, corrections persisted on subsequent reads, originals remained unchanged, all exports used corrections, and JSON included originals. Browser tests checked play/pause, refresh persistence, saved edits, download events, and responsive layout. Desktop/mobile screenshots were inspected.

## Machine-learning configuration

- Faster-Whisper 1.2.1, CTranslate2 4.8.2.
- Default model `small`, configured language `ur`, transcription task, beam size 5.
- Device/compute requested as auto; actual inference CPU/int8, 4 CPU threads.
- NVIDIA GPU exists, but CUDA cuBLAS DLL is unavailable. The default configuration retries on CPU and records fallback in metadata.
- Silero ONNX speech preflight always runs. ASR VAD filter enabled by default, threshold 0.5, minimum speech 250 ms, minimum silence 500 ms, speech padding 200 ms.
- No English transliteration or Urdu spelling replacement. Original ASR text, including its original whitespace, remains preserved.
- Language is configured Urdu; metadata explicitly distinguishes configured language from automatic detection.

## Demo procedure

1. Start API/frontend and upload permission-cleared Urdu speech.
2. Show actual processing stages and completed timestamped segments.
3. Play a segment; show automatic pause near its end.
4. Show Original, correct a word, save, and refresh.
5. Export SRT/TXT/JSON and inspect UTF-8 Urdu plus original/corrected JSON evidence.
6. Expand processing information and explain model/device/runtime/RTF.
7. Open evaluation, load original ASR, paste human-reviewed reference, calculate WER/CER.
8. Demonstrate additional permission-cleared mixed and noisy recordings using their actual results.
9. Upload generated silence and show no speech/zero transcript.
10. Demonstrate a corrupted recording failure and delete a finished test job.

Detailed walkthrough and sample attribution are in [TESTING.md](TESTING.md). The retained local completed FLEURS sample jobs can be used to immediately demonstrate editing/playback/exports.

## Known limitations

Accuracy depends on recording quality and model; one sample does not establish a general WER. Real noisy and naturally mixed Urdu-English recognition were not evaluated because no such recordings were provided. Mixed Urdu/Latin text handling and exports were exercised with corrected text. Segment timestamps are model estimates, not word-level forced alignment. VAD can miss quiet/short speech. Only `small` was loaded for runtime verification; other configured model choices were not downloaded/tested. Queue is process-local and editing has no multi-user concurrency/authentication features. Live transcription, diarization, translation, fine-tuning, and cloud deployment are outside implemented scope.

## Blockers

No blocker remains for the verified CPU prototype workflow. GPU inference remains unverified because `cublas64_12.dll` is missing; installing compatible CUDA/cuDNN libraries is required only if explicit GPU inference is desired. Mixed/noisy recording accuracy needs permission-cleared samples plus human-reviewed references. These are evaluation gaps, not fabricated claims of tested accuracy.
