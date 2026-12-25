# API reference

The API runs on `http://127.0.0.1:8001` by default. Interactive documentation is at `/docs`.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/health | Dependencies, configured limits, model settings |
| POST | /api/jobs | Multipart `file`; returns an accepted job with HTTP 202 |
| GET | /api/jobs?offset=0&limit=100 | Paginated job history |
| GET | /api/jobs/{uuid} | State, stage, and safe metadata |
| GET | /api/jobs/{uuid}/segments | Ordered transcript segments |
| PATCH | /api/jobs/{uuid}/segments/{id} | `{ "corrected_text": "..." }`; extra fields are rejected |
| GET | /api/jobs/{uuid}/media | Prepared WAV with byte-range playback support |
| GET | /api/jobs/{uuid}/export/{txt,srt,json} | Download the current saved transcript |
| DELETE | /api/jobs/{uuid} | Delete a finished, failed, or silent recording and transcript |
| POST | /api/evaluation | `{ "reference": "...", "hypothesis": "...", "job_id": null }` |

## Job statuses

`uploaded`, `queued`, `processing`, `completed`, `failed`, `silent`.

File extension, MIME type, size, and empty-file checks reject an upload immediately. Duration-limit and corrupt-file errors are found during background inspection and stored as failed jobs. No exact percentage is invented.

## Exports

Exports are generated in memory from current database corrections. They are not cached on disk.

- TXT and SRT use corrected text.
- JSON keeps both original and corrected text.
- SRT omits segments corrected to blank text and removes empty cue lines.
- All exports use UTF-8.

## Evaluation policy

WER and CER are calculated with jiwer 4. Only repeated whitespace is collapsed and trimmed. Case, punctuation, Urdu spelling, diacritics, numbers, English words, and codepoints stay unchanged. CER includes normalized spaces.

WER is word edits divided by reference words. CER is character edits divided by reference characters. Both can exceed 100%. An empty reference yields insertion counts under jiwer's documented behavior.

RTF is total processing runtime divided by decoded recording duration. It excludes queue waiting and includes first model initialization or download. Missing or zero recording duration yields no RTF.
