"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, getHealth } from "@/lib/api";
import type { Health, Job } from "@/types/api";
import { ErrorAlert } from "./ErrorAlert";
const accepted = ".wav,.mp3,.m4a,.mp4,.mov,.webm,.ogg,.flac,.aac";

async function inspectDuration(file: File): Promise<number> {
  const element = document.createElement(file.type.startsWith("video/") ? "video" : "audio");
  const url = URL.createObjectURL(file);
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => done(new Error("Browser could not inspect this recording. Try converting it to WAV or MP4.")), 15000);
    function done(error?: Error) { clearTimeout(timer); element.removeAttribute("src"); element.load(); URL.revokeObjectURL(url); if (error) reject(error); }
    element.preload = "metadata";
    element.onloadedmetadata = () => { const duration = element.duration; resolve(duration); done(); };
    element.onerror = () => done(new Error("This browser cannot read the recording. Backend still validates supported formats; try WAV, MP3, or MP4."));
    element.src = url;
  });
}

export function UploadDropzone() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const selection = useRef(0);
  const [file, setFile] = useState<File | null>(null);
  const [duration, setDuration] = useState<number | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => { let stopped = false; getHealth().then(value => { if (!stopped) { setHealth(value); setError(null); } }).catch(err => { if (!stopped) setError(err.message); }); return () => { stopped = true; }; }, [retry]);
  async function select(file: File | undefined) {
    if (!file || busy || !health) return;
    const token = ++selection.current;
    setError(null); setWarning(null); setDuration(null); setFile(null);
    const extension = `.${file.name.split(".").pop()?.toLowerCase()}`;
    if (!accepted.split(",").includes(extension)) { setError("Unsupported file extension. Choose an accepted audio or video format."); return; }
    if (file.size === 0 || file.size > health.limits.max_upload_mb * 1024 * 1024) { setError(`Choose a non-empty file smaller than ${health.limits.max_upload_mb} MB.`); return; }
    setChecking(true);
    try {
      const seconds = await inspectDuration(file);
      if (token !== selection.current) return;
      if (Number.isFinite(seconds) && seconds > health.limits.max_duration_minutes * 60) { setError(`Recording exceeds ${health.limits.max_duration_minutes} minutes.`); return; }
      if (Number.isFinite(seconds)) setDuration(seconds);
      else setWarning("Browser duration unavailable. Backend will enforce the duration limit.");
      setFile(file);
    } catch (err) {
      if (token === selection.current) { setFile(file); setWarning((err as Error).message); }
    } finally { if (token === selection.current) setChecking(false); }
  }
  async function submit() {
    if (!file || busy || checking) return;
    setBusy(true); setError(null);
    try { const body = new FormData(); body.append("file", file); const job = await api<Job>("/jobs", { method: "POST", body }); router.push(`/jobs/${job.id}`); }
    catch (err) { setError((err as Error).message); setBusy(false); }
  }
  return <div className="upload-layout"><section className="panel">
    <h2>Choose a recording</h2><p className="muted">Audio or video, processed on this machine.</p>
    <div className={`dropzone ${dragging ? "dragging" : ""}`} onDragOver={event => { event.preventDefault(); if (!busy) setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={event => { event.preventDefault(); setDragging(false); void select(event.dataTransfer.files[0]); }}>
      <p><strong>Drop your recording here</strong></p><p className="muted small">WAV · MP3 · M4A · MP4 · MOV · WEBM · OGG · FLAC · AAC</p>
      <input ref={input} type="file" accept={accepted} aria-label="Choose audio or video recording" className="sr-only" disabled={!health || busy} onChange={event => { void select(event.target.files?.[0]); event.target.value = ""; }} />
      <button disabled={!health || busy} onClick={() => input.current?.click()}>Browse files</button>
    </div>
    <p className="small muted" style={{ marginTop: 14 }}>{health ? `Up to ${health.limits.max_upload_mb} MB · ${health.limits.max_duration_minutes} minutes` : "Checking configured limits…"}</p>
    {checking && <p role="status">Inspecting recording…</p>}
    {file && <div className="notice"><strong className="filename" dir="auto">{file.name}</strong><p className="small" style={{ margin: 0 }}>{(file.size / 1024 / 1024).toFixed(2)} MB · {file.type || "unknown media type"}{duration !== null ? ` · ${duration.toFixed(1)} seconds` : ""}</p></div>}
    {warning && <p className="small muted" style={{ marginTop: 12 }}>{warning}</p>}
    <ErrorAlert message={error} />
    {!health && error && <button onClick={() => setRetry(value => value + 1)}>Retry API connection</button>}
    {health?.status === "degraded" && <p className="error">FFmpeg or ffprobe is missing. Configure the backend before starting.</p>}
    <button className="primary" style={{ marginTop: 20 }} disabled={!file || busy || checking || health?.status !== "ok"} onClick={() => void submit()}>{busy ? "Uploading…" : "Start Transcription"}</button>
  </section><aside className="panel"><p className="eyebrow">Before you begin</p><h2>Better audio, better results</h2><p className="muted">Use a clear recording with one person speaking at a time. Urdu and English terms are preserved as produced by the model.</p><hr style={{ border: 0, borderTop: "1px solid var(--line)", marginBlock: 22 }} /><h3>What happens next</h3><p className="muted">Audio is extracted, checked for speech, and transcribed. You can then play segments, correct text, and export your transcript.</p><p className="small muted">Recognition can be imperfect. Review the result before sharing it.</p></aside></div>;
}
