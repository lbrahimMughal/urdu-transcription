# Testing and verification

## Prepare permission-cleared recordings

Keep recordings outside Git or under ignored `data/`. Do not commit private or copyrighted recordings. Prepare:

1. Clean Urdu: one speaker, quiet room, 10–30 seconds.
2. Urdu-English code-switching: include naturally spoken technical terms such as Python or machine learning.
3. Noisy Urdu conversation: evaluate actual output and discuss imperfections without inventing an accuracy rate.
4. Silence: generate locally with the command below. This checks silence handling only, not Urdu accuracy.

```powershell
.\.venv\Scripts\python.exe scripts/generate_silence.py data/test-silence.wav --seconds 5
```

For speech samples, write a human-reviewed reference separately. Preserve punctuation/case consistently because the evaluation intentionally does not remove either. Browser Unicode rendering handles Urdu, Latin words, numbers, and punctuation; text is never manually reversed.

## Automated checks

From the repository root:

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
pnpm lint
pnpm typecheck
pnpm build
.\.venv\Scripts\python.exe -m pip check
```

API tests cover health, supported/unsupported uploads, empty and oversized files, request-body limits, queue limits, safe storage, pagination, IDs, missing media, editing, preserved originals, exports, evaluation, origins, and cleanup. Utility tests cover timestamps, UTF-8, normalization, WER/CER/RTF, ordering, and path containment. Worker tests use ASR doubles only in test code. The real Silero test uses ONNX inference, not a VAD double. FFmpeg tests generate WAV/MP3/MP4 and check actual normalization and corruption handling; they skip if binaries are unavailable.

## Full real workflow

Start the backend/frontend with the commands in README, then run:

```powershell
.\.venv\Scripts\python.exe scripts/verify_runtime.py --audio C:\Samples\permission-cleared-urdu.wav
pnpm test:e2e
```

The runtime script uploads real files through the API, waits for terminal status, checks silence produces zero segments, validates ordered timestamps, checks HTTP audio byte ranges, saves an edit, verifies original preservation, and inspects all three UTF-8 exports. It restores its edited segment afterward. It retains the completed speech job for review; its silence job is deleted.

Browser tests use installed Google Chrome. They check upload validation, WER/CER, mobile overflow, a real silence upload, and a completed real transcript's audio playback, segment pause, edit/save, refresh, preserved original, and downloads. The completed-transcript test uses a recording named `urdu-fleurs.wav`; adjust its selector to your own recording name. If no matching real completed job exists, that test is explicitly skipped.

## Verified setup and observed results

The checked setup was Windows 10/11 with PowerShell, Python 3.11, Node.js 22 or newer, pnpm 12.8.1, and FFmpeg on `PATH` or configured in `.env`.

The automated checks passed with **58 backend tests, zero skipped**, including real FFmpeg extraction tests and real Silero silence inference. All three browser workflow tests passed without skips. ESLint, TypeScript, the production build, and `pip check` passed. Starlette emits one TestClient deprecation warning about httpx; no test fails because of it.

Real runtime checks uploaded one licensed native Urdu FLEURS recording and MP3/MP4 copies made from that recording. No mock model was used:

| Input | Decoded duration | Pipeline runtime | Segments | Actual device |
| --- | --- | --- | --- | --- |
| WAV | 12.24 s | 8.544 s | 2 | CPU / int8 |
| MP3 | 12.24 s | 4.693 s | 2 | CPU / int8 |
| MP4 with video | 12.24 s | 4.630 s | 2 | CPU / int8 |

The first API speech job includes a GPU attempt and CPU fallback. Following jobs reused the CPU model. These timings are observations for this single recording, not performance guarantees. Silent WAV produced zero transcript segments and bypassed Whisper. The API verification checked playback byte ranges, timestamp ordering/bounds, corrections persisted on subsequent reads, originals remained unchanged, all exports used corrections, and JSON included originals. Browser tests checked play/pause, refresh persistence, saved edits, download events, and responsive layout.

Observed model configuration for these checks:

- Faster-Whisper 1.2.1 and CTranslate2 4.8.2.
- Model `small`, configured language `ur`, transcription task, beam size 5.
- Device and compute type requested as `auto`; actual inference ran on CPU with int8 and 4 CPU threads.
- An NVIDIA GPU was present, but the CUDA cuBLAS library was unavailable. The default configuration retried on CPU and recorded the fallback in job metadata.
- Silero ONNX speech preflight always ran. The Faster-Whisper VAD filter was enabled with threshold 0.5, minimum speech 250 ms, minimum silence 500 ms, and speech padding 200 ms.
- No English transliteration or Urdu spelling replacement is applied. Original ASR text, including its whitespace, is preserved.
- Metadata distinguishes a configured language from automatic detection.

## Not tested in these checks

- Mixed and noisy Urdu-English recognition accuracy, because no permission-cleared recordings with human-reviewed references were available.
- GPU inference, because the required CUDA libraries were not installed.
- Model sizes other than `small`, because the other models were not downloaded.
- Audio or video formats beyond the WAV, MP3, and MP4 inputs used in the tests.
- Accuracy on longer recordings or multi-speaker audio.

## Real verification sample attribution

A single sample was downloaded for local runtime verification from [Google FLEURS, Urdu Pakistan test split](https://huggingface.co/datasets/google/fleurs), row 0, ID 1806. The dataset is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit: Google FLEURS authors and recording contributors. The original downloaded WAV and generated MP3/MP4 copies remain only in ignored `.tools/`; the application's uploaded copies remain only in ignored `data/`. No audio or reference transcript is committed. This one recording establishes real inference capability; it does not establish general Urdu or code-switching accuracy.

## Mixed Urdu-English benchmark

The repository includes `scripts/benchmark.py` to compare configured Urdu (`ur`) with automatic language detection (`auto`) on local audio/reference pairs in ignored `data/benchmark/`. It reports WER, CER, and real-time factor and writes `docs/BENCHMARK.md` only when pairs are present. No benchmark result is published until a run has been done with permission-cleared recordings and human-reviewed references.
