import type { Config, ExtractionResult, Job } from "./types";

async function check<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Erreur HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const getConfig = () => fetch("/api/config").then((r) => check<Config>(r));

export interface Settings {
  provider: string;
  model: string;
  prompt: string;
}

export function uploadContract(file: File, { provider, model, prompt }: Settings) {
  const form = new FormData();
  form.append("file", file);
  form.append("provider", provider);
  form.append("model", model);
  form.append("prompt", prompt);
  return fetch("/api/jobs", { method: "POST", body: form }).then((r) => check<{ id: string }>(r));
}

export function analyseSample(name: string, { provider, model, prompt }: Settings) {
  const query = new URLSearchParams({ provider, model, prompt });
  return fetch(`/api/jobs/sample/${encodeURIComponent(name)}?${query}`, { method: "POST" }).then((r) =>
    check<{ id: string }>(r),
  );
}

export const getJob = (id: string) => fetch(`/api/jobs/${id}`).then((r) => check<Job>(r));

export async function downloadExcel(result: ExtractionResult) {
  const response = await fetch("/api/export/xlsx", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(result),
  });
  if (!response.ok) throw new Error(`Export impossible (HTTP ${response.status})`);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = result.source.replace(/\.[^.]+$/, "") + "_contractlens.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}
