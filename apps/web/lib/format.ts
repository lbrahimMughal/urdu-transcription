export function timestamp(value: number | null): string {
  if (value === null) return "—";
  const seconds = Math.max(0, Math.floor(value));
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60].map(part => String(part).padStart(2, "0")).join(":");
}
export const runtime = (value: number | null) => value === null ? "—" : `${value.toFixed(1)} s`;
export const isActive = (status: string) => ["uploaded", "queued", "processing"].includes(status);
