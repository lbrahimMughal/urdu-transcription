import type { Evaluation, Health, Job, Segment } from "@/types/api";
// Direct local API uploads avoid buffering large recordings in the Next.js proxy.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001/api";

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try { response = await fetch(`${API_BASE}${path}`, { cache: "no-store", ...options }); }
  catch { throw new Error("Cannot reach the local API. Start FastAPI on port 8001, then retry."); }
  if (!response.ok) {
    const payload: { detail?: unknown } = await response.json().catch(() => ({}));
    throw new Error(typeof payload.detail === "string" ? payload.detail : `Request failed (${response.status}). Check the input and try again.`);
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}
export const getHealth = () => api<Health>("/health");
export const getJobs = (offset = 0) => api<Job[]>(`/jobs?offset=${offset}&limit=100`);
export const getJob = (id: string) => api<Job>(`/jobs/${encodeURIComponent(id)}`);
export const getSegments = (id: string) => api<Segment[]>(`/jobs/${encodeURIComponent(id)}/segments`);
export const saveSegment = (jobId: string, id: number, text: string) => api<Segment>(`/jobs/${jobId}/segments/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ corrected_text: text }) });
export const evaluate = (reference: string, hypothesis: string, jobId: string | null) => api<Evaluation>("/evaluation", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ reference, hypothesis, job_id: jobId }) });
