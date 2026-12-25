import type { Job } from "@/types/api";
import { runtime, timestamp } from "@/lib/format";
export function ProcessingMetadata({ job }: { job: Job }) {
  const information = [
    ["Model", job.model_name], ["Language configuration", job.language_configuration],
    ["Language returned", `${job.detected_language ?? "—"}${job.runtime_metadata.language_source === "configured" ? " (configured)" : ""}`],
    ["Device", job.device], ["Compute type", job.compute_type], ["ASR VAD filter", job.vad_enabled ? "Enabled" : "Disabled"],
    ["CPU fallback", job.runtime_metadata.cpu_fallback ? "CUDA unavailable; used CPU" : "No"],
    ["Silence preflight", "Silero VAD (always)"], ["Recording duration", timestamp(job.duration_seconds)], ["Processing runtime", runtime(job.runtime_seconds)],
    ["Real-Time Factor", job.duration_seconds && job.runtime_seconds !== null ? (job.runtime_seconds / job.duration_seconds).toFixed(3) : "—"],
    ["Created", new Date(job.created_at).toLocaleString()], ["Beam size", String(job.runtime_metadata.beam_size ?? "—")],
    ["Speech detected", job.runtime_metadata.speech_seconds !== undefined ? `${Number(job.runtime_metadata.speech_seconds).toFixed(2)} s` : "—"],
    ["Faster-Whisper version", String(job.runtime_metadata.faster_whisper_version ?? "—")],
  ];
  return <details className="panel"><summary>Processing Information</summary><dl className="metadata">{information.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl><p className="small muted" style={{ marginTop: 20 }}>Runtime includes media preparation, VAD, recognition, and first-use model initialization. Queue waiting is excluded.</p></details>;
}
