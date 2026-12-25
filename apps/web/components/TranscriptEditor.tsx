"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Job, Segment } from "@/types/api";
import { AudioPlayer } from "./AudioPlayer";
import { TranscriptSegmentRow } from "./TranscriptSegmentRow";
import { ExportMenu } from "./ExportMenu";
import { ErrorAlert } from "./ErrorAlert";
export function TranscriptEditor({ job, segments, onDirty }: { job: Job; segments: Segment[]; onDirty: (dirty: boolean) => void }) {
  const audio = useRef<HTMLAudioElement>(null);
  const endTime = useRef<number | null>(null);
  const [showOriginal, setShowOriginal] = useState(false);
  const [dirtyIds, setDirtyIds] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const dirtyChanged = useCallback((id: number, dirty: boolean) => { setDirtyIds(current => { const next = new Set(current); if (dirty) next.add(id); else next.delete(id); return next; }); }, []);
  useEffect(() => { onDirty(dirtyIds.size > 0); }, [dirtyIds, onDirty]);
  useEffect(() => {
    function warn(event: BeforeUnloadEvent) { if (dirtyIds.size > 0) event.preventDefault(); }
    function navigation(event: MouseEvent) {
      const link = (event.target as HTMLElement).closest("a");
      if (dirtyIds.size && link?.href && !window.confirm("You have unsaved transcript edits. Leave this page and discard them?")) { event.preventDefault(); event.stopPropagation(); }
    }
    window.addEventListener("beforeunload", warn); document.addEventListener("click", navigation, true);
    return () => { window.removeEventListener("beforeunload", warn); document.removeEventListener("click", navigation, true); };
  }, [dirtyIds]);
  async function play(segment: Segment) {
    if (!audio.current) return;
    setError(null); audio.current.currentTime = segment.start_seconds; endTime.current = segment.end_seconds;
    try { await audio.current.play(); } catch { setError("Playback could not start. Use the audio controls and try again."); }
  }
  function timeUpdate() { if (audio.current && endTime.current !== null && audio.current.currentTime >= endTime.current) { audio.current.pause(); endTime.current = null; } }
  function seeking() { if (audio.current && endTime.current !== null && audio.current.currentTime > endTime.current) endTime.current = null; }
  return <div className="editor-layout"><AudioPlayer ref={audio} job={job} onTimeUpdate={timeUpdate} onSeeking={seeking} onEnded={() => { endTime.current = null; }} onError={() => setError("Playback audio could not be loaded. Check that the API is running and the local audio file exists.")} />
    <div className="panel"><div className="page-heading" style={{ marginBottom: 12 }}><div><h2>Transcript</h2><span className="small muted">{segments.length} segments · edits require Save segment</span></div><button aria-pressed={showOriginal} onClick={() => setShowOriginal(value => !value)}>{showOriginal ? "Hide Original" : "Show Original"}</button></div>
      <ExportMenu jobId={job.id} disabled={dirtyIds.size > 0} /><ErrorAlert message={error} />
      <div className="transcript-container">{segments.map(segment => <TranscriptSegmentRow key={segment.id} jobId={job.id} segment={segment} showOriginal={showOriginal} play={segment => void play(segment)} dirtyChanged={dirtyChanged} />)}</div>
    </div></div>;
}
