"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { getHealth, getJobs } from "@/lib/api";
import { runtime, timestamp } from "@/lib/format";
import type { Health, Job } from "@/types/api";
import { ErrorAlert } from "./ErrorAlert";
import { StatusBadge } from "./JobStatus";

export function JobList() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const [items, configuration] = await Promise.all([getJobs(offset), getHealth()]);
        if (!stopped) { setJobs(items); setHealth(configuration); setError(null); }
      } catch (err) { if (!stopped) setError((err as Error).message); }
      finally { if (!stopped) { setLoading(false); timer = setTimeout(poll, 4000); } }
    }
    void poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [offset, refresh]);
  return <div className="stack">
    <div className="page-heading"><div><p className="eyebrow">Recording workspace</p><h1>Your recordings</h1><p className="muted">Transcribe locally. Review every segment. Keep your original output.</p></div><Link className="button primary" href="/jobs/new">New Transcription</Link></div>
    <ErrorAlert message={error} />{error && <button onClick={() => setRefresh(value => value + 1)}>Retry connection</button>}
    {health?.status === "degraded" && <p className="notice">FFmpeg or ffprobe is unavailable. Configure it before uploading recordings.</p>}
    <div className="toolbar muted small"><span>Engine: Faster-Whisper</span><span>Model: {health?.configuration.model ?? "—"}</span><span>Language: {health?.configuration.language ?? "—"}</span><span>Storage: this machine</span></div>
    {loading ? <p className="loading" role="status">Loading recordings…</p> : jobs.length === 0 ? <section className="panel empty"><p className="eyebrow">Ready when you are</p><h2>No recordings yet</h2><p className="muted">Start with a clear Urdu or Urdu-English audio/video recording.</p><Link href="/jobs/new" className="button primary">Upload first recording</Link></section> : <div className="panel" style={{ padding: 0 }}><div className="table-wrap"><table><thead><tr><th>Recording</th><th>Status</th><th>Duration</th><th>Model / language</th><th>Runtime</th></tr></thead><tbody>{jobs.map(job => <tr key={job.id}><td><Link href={`/jobs/${job.id}`} className="file-link" dir="auto">{job.original_filename}</Link><span className="muted small">{new Date(job.created_at).toLocaleString()}</span></td><td><StatusBadge status={job.status} /></td><td>{timestamp(job.duration_seconds)}</td><td>{job.model_name} / {job.detected_language ?? job.language_configuration}</td><td>{runtime(job.runtime_seconds)}</td></tr>)}</tbody></table></div></div>}
    <div className="toolbar"><button disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 100))}>Previous</button><button disabled={jobs.length < 100} onClick={() => setOffset(value => value + 100)}>Next</button></div>
  </div>;
}
