"use client";
import { useState } from "react";
import { API_BASE } from "@/lib/api";
import { ErrorAlert } from "./ErrorAlert";
export function ExportMenu({ jobId, disabled }: { jobId: string; disabled: boolean }) {
  const [exporting, setExporting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function download(format: string) {
    if (exporting || disabled) return;
    setExporting(format); setError(null);
    try {
      const response = await fetch(`${API_BASE}/jobs/${jobId}/export/${format}`);
      if (!response.ok) { const payload = await response.json(); throw new Error(payload.detail || "Export failed."); }
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a"); anchor.href = url; anchor.download = `transcript-${jobId}.${format}`; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) { setError((err as Error).message); } finally { setExporting(null); }
  }
  return <div><div className="toolbar" aria-label="Export corrected transcript">{["txt", "srt", "json"].map(format => <button key={format} disabled={disabled || exporting !== null} onClick={() => void download(format)}>{exporting === format ? "Exporting…" : `Export ${format.toUpperCase()}`}</button>)}</div><ErrorAlert message={error} />{disabled && <p className="small muted">Save all edits before exporting.</p>}</div>;
}
