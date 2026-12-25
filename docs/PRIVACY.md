# Privacy and local storage

Recordings and transcripts are stored on the local machine.

| Path | Contents |
| --- | --- |
| `data/uploads/` | Unchanged original uploads |
| `data/processed/` | Normalized playback WAV files |
| `data/app.db` | Job metadata and both transcript versions |
| `data/models/` | Downloaded model weights |

These directories and `.env` are ignored by Git. No copyrighted or private sample audio is committed.

## Deletion

Deleting a job removes its original upload, processed audio, transcript rows, and any known job export files. The model cache and unrelated files remain. Delete is unavailable while a job is active.

## Paths and logs

Paths use UUID-generated names and are limited to the configured storage root. Media routes do not accept filesystem paths. Background failures are logged locally without transcript contents. Logs may contain local file paths and decoder diagnostics.

## Network access

Model downloads contact Hugging Face. Uploaded recordings are never sent to that service.

## Access control

This local application has no multi-user access controls. Keep it on loopback and use a trusted computer.
