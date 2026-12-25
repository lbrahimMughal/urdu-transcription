# Partner setup: Urdu Transcription Software

This guide sets up the shared source ZIP on another Windows 10/11 machine using PowerShell. Start here rather than using the original machine's paths in README.md.

The ZIP includes source code, tests, documentation, `.env.example`, and dependency lockfiles. It excludes the original machine's `.env`, recordings, transcripts, SQLite database, downloaded model weights, FFmpeg binaries, Python environment, Node dependencies, build output, and test artifacts. Your machine creates its own local data when you run the application.

## 1. Install required software

Skip individual installation commands if the matching software is already installed. Use 64-bit Windows and Python 3.11 for the supplied tested Python lockfile. Node.js must be 22 or newer.

```powershell
winget --version
winget install --id OpenJS.NodeJS.LTS --exact --source winget --accept-package-agreements --accept-source-agreements
winget install --id Python.Python.3.11 --exact --source winget --accept-package-agreements --accept-source-agreements
winget install --id Gyan.FFmpeg --exact --source winget --accept-package-agreements --accept-source-agreements
```

Close PowerShell and open a new window so installed programs appear on PATH. Then install the project's pinned pnpm version:

```powershell
node --version
npm --version
npm install --global pnpm@12.8.1
pnpm --version
python --version
ffmpeg -version
ffprobe -version
```

If `python` is unavailable or points to another version, check the Windows Python launcher:

```powershell
py -3.11 --version
```

Use `py -3.11 -m venv .venv` instead of `python -m venv .venv` in step 3 when selecting Python 3.11 explicitly.

If `winget` is unavailable, install/update Microsoft's App Installer, or use the official [Node.js downloads](https://nodejs.org/en/download), [Python 3.11.9 Windows installers](https://www.python.org/downloads/release/python-3119/), and [FFmpeg Windows builds](https://ffmpeg.org/download.html). WinGet command options are documented by [Microsoft](https://learn.microsoft.com/en-us/windows/package-manager/winget/install).

## 2. Extract the ZIP

This example assumes the shared file is saved in Downloads. The ZIP contains a top-level `prototype2` folder. Adjust the ZIP path if you saved it elsewhere. Extract to a new location to avoid overwriting another copy.

```powershell
New-Item -ItemType Directory -Path "$env:USERPROFILE\Projects" -Force | Out-Null
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\urdu-transcription-share.zip" -DestinationPath "$env:USERPROFILE\Projects"
Set-Location "$env:USERPROFILE\Projects\prototype2"
```

All following commands run from this extracted `prototype2` folder.

## 3. Download frontend and backend dependencies

```powershell
pnpm install --frozen-lockfile
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
```

The Python command downloads FastAPI, Uvicorn, SQLAlchemy, Pydantic, Faster-Whisper, CTranslate2, Silero's ONNX runtime dependencies, jiwer, and test dependencies. `pnpm install` downloads Next.js, React, Tailwind CSS, TypeScript, ESLint, and browser-test tooling. Do not install these packages separately. SQLite is provided through Python; Docker, Redis, and CUDA are not required.

Commands call the virtual environment's Python directly, so PowerShell activation and execution-policy changes are unnecessary. The lockfile was tested on Python 3.11/Windows. If you intentionally use a different Python version and a pinned wheel is unavailable, use `apps/api/requirements.txt` instead and rerun the checks in step 7.

## 4. Create local settings

Create `.env` only if it does not already exist:

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
```

The defaults use multilingual Whisper `small`, Urdu (`ur`), and automatic device/compute selection. For a reliable first demonstration without installing CUDA, edit these two existing lines in `.env`:

```dotenv
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

Keep these defaults if FFmpeg and ffprobe are on PATH:

```dotenv
FFMPEG_BINARY=ffmpeg
FFPROBE_BINARY=ffprobe
```

If you extracted FFmpeg manually, replace those values with your machine's actual paths, for example:

```dotenv
FFMPEG_BINARY=C:/Tools/ffmpeg/bin/ffmpeg.exe
FFPROBE_BINARY=C:/Tools/ffmpeg/bin/ffprobe.exe
```

Do not copy someone else's `.env` containing machine-specific paths. No frontend `.env.local` is required for the standard ports. Upload limit defaults to 200 MB and recording duration to 60 minutes; all settings are described in CONFIGURATION.md.

## 5. Download the speech model

Internet is required for the initial model download. The application downloads `small` automatically on the first recording that contains speech. You can download/load it in advance from the project root:

```powershell
.\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', download_root='data/models'); print('Whisper small downloaded and loaded successfully')"
```

The model cache is under `data/models`. This command downloads model weights and verifies that they load; it is not an accuracy test. Silero VAD's ONNX model is included with the installed Faster-Whisper package. Windows symlink-cache warnings can be ignored if loading succeeds. A cached model can run offline; recordings remain local.

## 6. Start the application

Open two PowerShell terminals and navigate to the extracted project root in each.

Terminal 1: backend

```powershell
Set-Location "$env:USERPROFILE\Projects\prototype2"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8001
```

Terminal 2: frontend

```powershell
Set-Location "$env:USERPROFILE\Projects\prototype2"
pnpm dev
```

Open <http://127.0.0.1:3000>. Backend health is <http://127.0.0.1:8001/api/health> and interactive API documentation is <http://127.0.0.1:8001/docs>.

In another terminal, confirm the backend dependencies are available:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8001/api/health'
```

Expect `status: ok` and both FFmpeg dependency flags to be true. If the status is `degraded`, correct FFmpeg/PATH settings and restart the backend. If port 8001 is occupied, stop only the conflicting service you own or choose another port and configure `NEXT_PUBLIC_API_URL` in `apps/web/.env.local` as described in README.md.

Keep the backend/frontend terminals open during use. Stop each with Ctrl+C. Uploaded media, transcripts, and the database are created in this machine's `data` folder.

## 7. Verify the shared project

Run backend checks from the project root:

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

Run frontend checks. Build before typechecking a fresh extraction so Next.js generates its route types:

```powershell
pnpm lint
pnpm build
pnpm typecheck
```

The original development machine passed 58 backend tests and three browser tests. FFmpeg integration tests skip if the binaries are unavailable. These historical counts do not replace running tests on your own machine.

Create a silent recording and check the real API workflow with both servers running:

```powershell
.\.venv\Scripts\python.exe scripts/generate_silence.py data/test-silence.wav --seconds 5
.\.venv\Scripts\python.exe scripts/verify_runtime.py
```

For speech verification, provide your own permission-cleared Urdu WAV/MP3/video recording:

```powershell
.\.venv\Scripts\python.exe scripts/verify_runtime.py --audio 'C:\Samples\permission-cleared-urdu.wav'
```

Optional browser tests require installed Google Chrome, because the project's Playwright configuration uses `channel: chrome`:

```powershell
winget install --id Google.Chrome --exact --source winget --accept-package-agreements --accept-source-agreements
pnpm test:e2e
```

Run browser tests with both servers running and `data/test-silence.wav` generated. No separate Playwright Chromium download is needed when using installed Chrome. The completed-transcript browser test expects a real completed recording named `urdu-fleurs.wav`; on a fresh machine it skips unless you upload your own permission-cleared file under that name or update the selector in `apps/web/tests/workflow.spec.ts`. The ZIP contains no sample audio/database jobs. See docs/TESTING.md for the full demonstration procedure.

## 8. Demonstrate the prototype

Upload speech, watch the actual processing stages, play a timestamped segment, show the original ASR output, save a correction, refresh, and export TXT/SRT/JSON. Use the evaluation page with a human-reviewed reference to measure WER/CER. Upload generated silence to show that it creates no transcript.

CPU operation is sufficient for the prototype. Model quality depends on the recording and model size; this package does not imply measured accuracy for mixed or noisy speech.
