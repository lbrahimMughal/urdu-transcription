# Testing and demonstration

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

## Real verification sample attribution

A single sample was downloaded for local runtime verification from [Google FLEURS, Urdu Pakistan test split](https://huggingface.co/datasets/google/fleurs), row 0, ID 1806. The dataset is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit: Google FLEURS authors and recording contributors. The original downloaded WAV and generated MP3/MP4 copies remain only in ignored `.tools/`; the application's uploaded copies remain only in ignored `data/`. No audio or reference transcript is committed. This one recording establishes real inference capability; it does not establish general Urdu or code-switching accuracy.

## University demonstration

1. Start API on 127.0.0.1:8001 and frontend on 127.0.0.1:3000.
2. Show the recordings dashboard and local-storage note.
3. Upload a clean Urdu WAV/MP3. Show the actual inspection, preparation, VAD, model, recognition, and saving stages.
4. Open the completed job; show ordered timestamped Urdu segments.
5. Play the whole recording, then play one segment and observe it pause at its end.
6. Click Show Original. Edit a word in the corrected field and click Save segment.
7. Refresh. Show the correction persisted and original output remained unchanged.
8. Export TXT, SRT, JSON. Open SRT in a UTF-8 editor; inspect cue timestamps and Urdu text. Show JSON contains both versions.
9. Expand Processing Information; explain model, language source, CPU/int8, VAD, duration, runtime, and RTF.
10. Open Evaluation, load original ASR, paste a human-reviewed reference, and calculate WER/CER. RTF includes first-use initialization and excludes queue waiting.
11. Upload a permission-cleared mixed Urdu-English recording. Discuss its actual output; correct errors where needed.
12. Upload noisy Urdu speech and explain any recognition limitations observed.
13. Upload generated silence. Show “No speech was detected in this recording” and no generated transcript.
14. Upload corrupted media or a video without an audio track; show the useful failure message.
15. Delete a finished test job and show its recording/transcript disappeared.

## Acceptance evidence

Final observed counts and runtime results are recorded in [DELIVERY.md](DELIVERY.md). Marking code implemented is separate from proving recognition accuracy. No synthetic silence or mocked unit test is evidence of Urdu speech accuracy.
