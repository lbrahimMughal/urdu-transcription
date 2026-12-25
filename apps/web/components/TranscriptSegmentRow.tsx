"use client";
import { useEffect, useState } from "react";
import { saveSegment } from "@/lib/api";
import { timestamp } from "@/lib/format";
import type { Segment } from "@/types/api";
import { ErrorAlert } from "./ErrorAlert";
export function TranscriptSegmentRow({ jobId, segment, showOriginal, play, dirtyChanged }: { jobId: string; segment: Segment; showOriginal: boolean; play: (segment: Segment) => void; dirtyChanged: (id: number, dirty: boolean) => void }) {
  const [text, setText] = useState(segment.corrected_text);
  const [savedText, setSavedText] = useState(segment.corrected_text);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = text !== savedText;
  useEffect(() => { dirtyChanged(segment.id, dirty || saving); }, [segment.id, dirty, saving, dirtyChanged]);
  async function save() {
    if (!dirty || saving) return;
    setSaving(true); setError(null);
    try { const result = await saveSegment(jobId, segment.id, text); setSavedText(result.corrected_text); setSaved(true); }
    catch (err) { setError((err as Error).message); } finally { setSaving(false); }
  }
  return <section className="segment"><div className="segment-top"><span className="timestamp">{String(segment.segment_index).padStart(2, "0")} · {timestamp(segment.start_seconds)} — {timestamp(segment.end_seconds)}</span><button onClick={() => play(segment)} aria-label={`Play segment ${segment.segment_index}`}>Play segment</button></div>
    <label htmlFor={`segment-${segment.id}`} className="small">Corrected text · segment {segment.segment_index}</label><textarea id={`segment-${segment.id}`} dir="auto" lang="ur" className="transcript-text" value={text} maxLength={20000} disabled={saving} onChange={event => { setText(event.target.value); setSaved(false); }} />
    {showOriginal && <div><p className="small muted" style={{ marginTop: 12, marginBottom: 0 }}>Original ASR output (preserved)</p><p className="original transcript-text" dir="auto" lang="ur">{segment.original_text}</p></div>}
    <div className="toolbar" style={{ marginTop: 10 }}><button disabled={!dirty || saving} onClick={() => void save()}>{saving ? "Saving…" : "Save segment"}</button><span className="save-note" role="status">{saving ? "Saving…" : dirty ? "Unsaved changes" : saved ? "Saved" : ""}</span></div><ErrorAlert message={error} />
  </section>;
}
