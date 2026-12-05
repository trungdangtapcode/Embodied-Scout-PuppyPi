import { apiPath, api as baseApi } from "../../shared/api";
export async function registrationApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    return await baseApi<T>(path, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}
export const registrationPost = <T>(path: string, body?: unknown) =>
  registrationApi<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
  });

export type Prompt = { points: number[][]; labels: number[]; box: number[] | null };
export type Source = {
  id: string;
  canonical_sha: string;
  width: number;
  height: number;
  captured_at: string;
  frame_id: string;
  kind: string;
};
export type Candidate = {
  mask_sha: string;
  bbox: number[] | null;
  foreground_pixels: number;
  model_mask_quality_score: number | null;
};
export type ParentMask = { job_id: string; candidate: number };
export type MaskOperation = {
  tool: "lasso" | "brush" | "wand";
  mode: "add" | "subtract" | "replace";
  points: number[][];
  radius: number;
  tolerance: number;
};
export type MaskRecipe = {
  version: number;
  kind: string;
  mode?: string;
  parent?: ParentMask;
  undo?: ParentMask | null;
  preferred_candidate?: number;
};
export type Draft = {
  id: string;
  status: string;
  revision: number;
  image: Source | null;
  views: {
    ordinal: number;
    image_id: string;
    crop_sha: string;
    mask_sha: string;
    source: Source;
  }[];
  job: null | {
    id: string;
    image_id: string;
    revision: number;
    status: string;
    prompt: Prompt;
    request?: MaskRecipe;
    error: { code: string; message: string } | null;
    result: null | {
      candidates: Candidate[];
      metrics: { cache_hit?: boolean; total_s: number };
      provenance?: { method: string };
      logits_sha?: string | null;
    };
  };
};
export type Overview = {
  discarded_count: number;
  enabled: boolean;
  worker: { alive: boolean; status: string; error: { message: string } | null } | null;
  drafts: Pick<Draft, "id" | "status">[];
};
export type AppendTarget = { id: string; name: string; gallery_revision: number };
export const registrationBlob = (sha: string) => apiPath(`/enrollments/blobs/${sha}`);
export const emptyPrompt = (): Prompt => ({ points: [], labels: [], box: null });
