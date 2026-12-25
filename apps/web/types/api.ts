export type JobStatus = "uploaded" | "queued" | "processing" | "completed" | "failed" | "silent";
export interface Job {
  id: string; original_filename: string; media_type: string; status: JobStatus; stage: string;
  created_at: string; started_at: string | null; completed_at: string | null;
  duration_seconds: number | null; runtime_seconds: number | null; detected_language: string | null;
  model_name: string; language_configuration: string; device: string; compute_type: string;
  vad_enabled: boolean; error_message: string | null; runtime_metadata: Record<string, unknown>;
}
export interface Segment { id: number; segment_index: number; start_seconds: number; end_seconds: number; original_text: string; corrected_text: string; updated_at: string }
export interface Health { status: string; dependencies: { ffmpeg: boolean; ffprobe: boolean }; limits: { max_upload_mb: number; max_duration_minutes: number }; configuration: { model: string; language: string; vad_enabled: boolean } }
export interface Evaluation { wer: number; cer: number; rtf: number | null; duration_seconds: number | null; runtime_seconds: number | null; normalization: string }
