"use client";
import { useEffect, useState } from "react";
import { evaluate, getJobs, getSegments } from "@/lib/api";
import { runtime } from "@/lib/format";
import type { Evaluation, Job } from "@/types/api";
import { ErrorAlert } from "./ErrorAlert";
export function EvaluationPanel() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState("");
  const [reference, setReference] = useState("");
  const [hypothesis, setHypothesis] = useState("");
  const [result, setResult] = useState<Evaluation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  useEffect(() => { getJobs().then(items => setJobs(items.filter(job => job.status === "completed"))).catch(err => setError(err.message)); }, []);
  async function loadOriginal() {
    if (!jobId) return;
    setLoading(true); setError(null);
    try { const segments = await getSegments(jobId); setHypothesis(segments.map(segment => segment.original_text).join(" ")); setResult(null); }
    catch (err) { setError((err as Error).message); } finally { setLoading(false); }
  }
  async function calculate() {
    if (busy || loading) return;
    setBusy(true); setError(null);
    try { setResult(await evaluate(reference, hypothesis, jobId || null)); } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  }
  function changed() { setResult(null); }
  return <section className="panel"><div style={{ maxWidth: 500, marginBottom: 24 }}><label htmlFor="evaluation-job">Recording metadata (optional)</label><select id="evaluation-job" value={jobId} disabled={busy || loading} onChange={event => { setJobId(event.target.value); changed(); }}><option value="">Compare text without recording metadata</option>{jobs.map(job => <option key={job.id} value={job.id}>{job.original_filename}</option>)}</select><button disabled={!jobId || loading || busy} onClick={() => void loadOriginal()} style={{ marginTop: 10 }}>{loading ? "Loading…" : "Load original ASR text"}</button></div>
    <div className="evaluation-grid"><div><label htmlFor="reference">Reference transcription</label><p className="small muted">Human-verified text used as ground truth.</p><textarea id="reference" className="transcript-text" dir="auto" value={reference} maxLength={200000} disabled={busy || loading} onChange={event => { setReference(event.target.value); changed(); }} rows={6} /></div><div><label htmlFor="hypothesis">ASR transcription</label><p className="small muted">Original model output or text pasted for comparison.</p><textarea id="hypothesis" className="transcript-text" dir="auto" value={hypothesis} maxLength={200000} disabled={busy || loading} onChange={event => { setHypothesis(event.target.value); changed(); }} rows={6} /></div></div>
    <p className="small muted" style={{ marginTop: 16 }}>Whitespace is collapsed and trimmed. Case, punctuation, letters, and scripts stay unchanged. CER includes normalized spaces. Empty reference counts insertions; rates may exceed 100%.</p>
    <button className="primary" disabled={busy || loading} onClick={() => void calculate()}>{busy ? "Calculating…" : "Calculate WER / CER"}</button><ErrorAlert message={error} />
    {result && <div aria-live="polite"><div className="metrics">{[["WER · Word Error Rate", `${(result.wer * 100).toFixed(2)}%`], ["CER · Character Error Rate", `${(result.cer * 100).toFixed(2)}%`], ["Real-Time Factor", result.rtf === null ? "—" : result.rtf.toFixed(3)]].map(([label, value]) => <div key={label}><p className="small muted">{label}</p><p className="metric-value">{value}</p></div>)}</div><div className="toolbar muted small"><span>Recording duration: {runtime(result.duration_seconds)}</span><span>Processing runtime: {runtime(result.runtime_seconds)}</span></div>{result.rtf === null && <p className="small muted" style={{ marginTop: 10 }}>Select a completed recording to include duration, runtime, and RTF.</p>}</div>}
  </section>;
}
