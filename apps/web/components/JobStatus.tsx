import type { Job } from "@/types/api";
const stages = [
  ["queued", "Upload complete · queued"], ["inspecting", "Inspecting media"], ["preparing", "Preparing audio"],
  ["detecting", "Detecting speech"], ["loading_model", "Loading model"], ["transcribing", "Running speech recognition"],
  ["saving", "Saving transcript"], ["completed", "Completed"],
];
export function StatusBadge({ status }: { status: string }) { return <span className={`badge ${status}`}>{status}</span>; }
export function JobProgress({ job }: { job: Job }) {
  const index = stages.findIndex(([key]) => key === job.stage);
  return <section className="panel" aria-live="polite"><h2>Processing your recording</h2><p className="muted">This page updates automatically. Longer recordings take more time on CPU.</p>
    <ol className="stages">{stages.map(([key, label], i) => <li key={key} className={`stage ${i === index ? "current" : ""}`} aria-current={i === index ? "step" : undefined}><span className="stage-number">{i < index ? "✓" : i + 1}</span>{label}{i === index ? "…" : ""}</li>)}</ol>
    {job.stage === "loading_model" && <p className="notice">First use may download model weights. Internet is needed for this download; recordings stay local.</p>}
  </section>;
}
