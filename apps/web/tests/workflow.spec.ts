import { test, expect } from "@playwright/test";
import path from "node:path";
const api = process.env.TEST_API_URL || "http://127.0.0.1:8001/api";
const root = path.resolve(process.cwd(), "../..");

test("dashboard, upload validation, evaluation and responsive layout", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your recordings" })).toBeVisible();
  await page.goto("/jobs/new");
  await expect(page.getByRole("button", { name: "Browse files" })).toBeEnabled();
  await page.getByLabel("Choose audio or video recording").setInputFiles({ name: "bad.exe", mimeType: "application/octet-stream", buffer: Buffer.from("invalid") });
  await expect(page.getByRole("alert").filter({ hasText: "Unsupported" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start Transcription" })).toBeDisabled();
  await page.goto("/evaluation");
  await page.getByLabel("Reference transcription", { exact: true }).fill("ہم اردو بولتے ہیں");
  await page.getByLabel("ASR transcription", { exact: true }).fill("ہم اردو لکھتے ہیں");
  await page.getByRole("button", { name: "Calculate WER / CER" }).click();
  await expect(page.getByText("25.00%", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("real silent WAV uploads through browser and skips transcription", async ({ page, request }) => {
  await page.goto("/jobs/new");
  await expect(page.getByRole("button", { name: "Browse files" })).toBeEnabled();
  await page.getByLabel("Choose audio or video recording").setInputFiles(path.join(root, "data/test-silence.wav"));
  await expect(page.getByRole("button", { name: "Start Transcription" })).toBeEnabled();
  await page.getByRole("button", { name: "Start Transcription" }).click();
  await expect(page).toHaveURL(/\/jobs\/[a-f0-9-]+$/);
  await expect(page.getByRole("heading", { name: "No speech was detected in this recording." })).toBeVisible({ timeout: 60000 });
  const id = page.url().split("/").pop();
  const response = await request.get(`${api}/jobs/${id}/segments`);
  expect(await response.json()).toEqual([]);
  expect((await request.delete(`${api}/jobs/${id}`)).status()).toBe(204);
});

test("real completed transcript supports playback, edits, refresh and downloads", async ({ page, request }) => {
  const jobs = await (await request.get(`${api}/jobs`)).json();
  const job = jobs.find((job: { status: string; original_filename: string }) => job.status === "completed" && job.original_filename === "urdu-fleurs.wav");
  test.skip(!job, "Run scripts/verify_runtime.py with a real Urdu recording before this browser test.");
  const endpoint = `${api}/jobs/${job.id}/segments`;
  const before = (await (await request.get(endpoint)).json())[0];
  await page.goto(`/jobs/${job.id}`);
  await expect(page.getByRole("heading", { name: "Transcript", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Show Original" }).click();
  const text = page.getByLabel("Corrected text · segment 1", { exact: true });
  const corrected = `${before.original_text.trim()} Python`;
  await text.fill(corrected);
  await expect(page.getByRole("button", { name: "Export SRT" })).toBeDisabled();
  await page.getByRole("button", { name: "Save segment", exact: true }).first().click();
  await expect(page.getByText("Saved", { exact: true }).first()).toBeVisible();
  await page.reload();
  await expect(text).toHaveValue(corrected);
  const after = (await (await request.get(endpoint)).json())[0];
  expect(after.original_text).toBe(before.original_text);
  await page.getByRole("button", { name: "Play segment 1", exact: true }).click();
  await expect.poll(() => page.locator("audio").evaluate((element: HTMLAudioElement) => !element.paused)).toBe(true);
  await expect.poll(() => page.locator("audio").evaluate((element: HTMLAudioElement) => element.currentTime)).toBeGreaterThanOrEqual(before.start_seconds);
  // Shorten the first passage in the player clock to exercise the segment-end pause.
  await page.locator("audio").evaluate((element: HTMLAudioElement, end: number) => { element.currentTime = Math.max(0, end - .15); }, before.end_seconds);
  await expect.poll(() => page.locator("audio").evaluate((element: HTMLAudioElement) => element.paused)).toBe(true);
  for (const format of ["TXT", "SRT", "JSON"]) {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: `Export ${format}` }).click();
    const download = await pending;
    expect(download.suggestedFilename()).toContain(`.${format.toLowerCase()}`);
  }
  await request.patch(`${endpoint}/${before.id}`, { data: { corrected_text: before.corrected_text } });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
