# Known limitations

- Noise and overlapping speakers reduce accuracy. No general accuracy rate is claimed.
- Urdu-English quality depends on the model and audio. English spellings are kept when produced, but they are not guaranteed.
- Timestamps are segment-level model estimates, not guaranteed word alignment. Invalid bounds are clamped and overlaps are trimmed before storage.
- VAD can miss quiet or very short speech. Thresholds are configurable.
- The first download affects runtime and RTF. Long recordings are slower on CPU.
- No continuous live transcription, speaker diarization, translation, fine-tuning, authentication, or cloud deployment.
- This is a single-process local prototype. Stopping the API interrupts pending jobs; upload again to retry.
- The SQLite schema initializes automatically. Later schema changes need a migration or a deliberate data reset. No destructive reset happens automatically.
- Only the `small` model was used for runtime verification in the delivery report. Other model choices are configurable but were not downloaded or tested there.
- GPU inference was not verified on the original machine because the CUDA cuBLAS library was missing. CPU with int8 works.
- Mixed and noisy speech accuracy was not measured because no permission-cleared samples were available.

These are evaluation gaps, not measured accuracy claims.
