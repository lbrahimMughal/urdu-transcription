"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getJob, getSegments } from "@/lib/api";
import { isActive } from "@/lib/format";
import type { Job, Segment } from "@/types/api";
import { ErrorAlert } from "./ErrorAlert";
import { JobProgress, StatusBadge } from "./JobStatus";
import { ProcessingMetadata } from "./ProcessingMetadata";
import { TranscriptEditor } from "./TranscriptEditor";
export function JobWorkspace({ id }: { id: string }) {
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let stopped = false; let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const value = await getJob(id);
        const entries = value.status === "completed" ? await getSegments(id) : [];
        if (stopped) return;
        setJob(value); setError(null);
        if (value.status === "completed") setSegments(entries);
        if (isActive(value.status) || value.runtime_seconds === null) timer = setTimeout(poll, 1500);
      } catch (err) { if (!stopped) { setError((err as Error).message); timer = setTimeout(poll, 5000); } }
    }
    void poll(); return () => { stopped = true; clearTimeout(timer); };
  }, [id, retry]);
  async function remove() {
    if (dirty || deleting || !window.confirm("Delete this recording, prepared audio, and both transcript versions permanently?")) return;
    setDeleting(true);
    try { await api<void>(`/jobs/${id}`, { method: "DELETE" }); router.push("/"); }
    catch (err) { setError((err as Error).message); setDeleting(false); }
  }
  if (!job) return <><ErrorAlert message={error} />{error ? <button onClick={() => setRetry(value => value + 1)}>Retry</button> : <p className="loading" role="status">Loading recording…</p>}</>;
  return <div className="stack"><div className="page-heading"><div><Link href="/" className="small muted">Recordings /</Link><h1 className="filename" dir="auto" style={{ marginTop: 10 }}>{job.original_filename}</h1><StatusBadge status={job.status} /></div>{!isActive(job.status) && <button className="danger" disabled={deleting || dirty} onClick={() => void remove()}>{deleting ? "Deleting…" : "Delete recording"}</button>}</div>
    <ErrorAlert message={error || job.error_message} />
    {isActive(job.status) && <JobProgress job={job} />}
    {job.status === "silent" && <section className="panel empty"><h2>No speech was detected in this recording.</h2><p className="muted">Silero VAD found no speech. No transcript was generated.</p><Link className="button primary" href="/jobs/new">Try another recording</Link></section>}
    {job.status === "failed" && <Link className="button" href="/jobs/new">Upload another recording</Link>}
    {job.status === "completed" && <TranscriptEditor job={job} segments={segments} onDirty={setDirty} />}
    <ProcessingMetadata job={job} />
  </div>;
}
