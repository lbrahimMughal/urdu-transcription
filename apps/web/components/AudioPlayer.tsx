"use client";
import { forwardRef } from "react";
import { API_BASE } from "@/lib/api";
import type { Job } from "@/types/api";
import { runtime, timestamp } from "@/lib/format";
export const AudioPlayer = forwardRef<HTMLAudioElement, { job: Job; onTimeUpdate: () => void; onSeeking: () => void; onEnded: () => void; onError: () => void }>(function AudioPlayer({ job, onTimeUpdate, onSeeking, onEnded, onError }, ref) {
  return <aside className="panel player-panel"><p className="eyebrow">Listen &amp; review</p><h2>Recording</h2><p className="filename muted" dir="auto">{job.original_filename}</p><audio ref={ref} controls preload="metadata" src={`${API_BASE}/jobs/${job.id}/media`} onTimeUpdate={onTimeUpdate} onSeeking={onSeeking} onEnded={onEnded} onError={onError} aria-label="Recording playback" /><dl><dt>Duration</dt><dd>{timestamp(job.duration_seconds)}</dd><dt style={{ marginTop: 16 }}>Processing runtime</dt><dd>{runtime(job.runtime_seconds)}</dd></dl><p className="small muted" style={{ marginTop: 20 }}>Use “Play segment” to hear one passage. Timestamps refer to the prepared recording.</p></aside>;
});
