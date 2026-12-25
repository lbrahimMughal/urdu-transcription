# Known limitations

- Noise and overlapping speakers reduce accuracy. No general accuracy rate is claimed.
- Urdu-English quality depends on the model and audio. English spellings are kept when produced, but they are not guaranteed.
- Timestamps are segment-level model estimates, not guaranteed word alignment. Invalid bounds are clamped and overlaps are trimmed before storage.
- VAD can miss quiet or very short speech. Thresholds are configurable.
- The first download affects runtime and RTF. Long recordings are slower on CPU.
- No continuous live transcription, speaker diarization, translation, fine-tuning, authentication, or cloud deployment.
- This is a single-process local application. Stopping the API interrupts pending jobs; upload again to retry.
- The SQLite schema initializes automatically. Later schema changes need a migration or a deliberate data reset. No destructive reset happens automatically.
- Only the `small` model was used for runtime verification. Other model choices are configurable but were not downloaded or tested in those checks.
- GPU inference was not verified in the recorded verification environment because the CUDA cuBLAS library was missing. CPU with int8 works.
- Mixed and noisy speech accuracy was not measured because no permission-cleared samples with human-reviewed references were available.
- The single FLEURS sample used for runtime verification does not establish general Urdu or code-switching accuracy.
- Only WAV, MP3, and MP4 inputs were exercised with real media; other listed formats were not tested with real recordings.
- Longer and multi-speaker recordings were not tested.

These are evaluation gaps, not measured accuracy claims.
