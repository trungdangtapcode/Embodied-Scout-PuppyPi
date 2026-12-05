import { t, getLocale } from "./i18n";

// A robot page has one immutable target for its entire document lifetime.
// A switch opens a new document, so a late task cannot read a new robot's base.
export const robotId = /^\/robots\/([a-z0-9][a-z0-9-]{0,62})$/.exec(location.pathname)?.[1] ?? null;
const apiBase = robotId ? "/api/robots/" + encodeURIComponent(robotId) : "/api";
export const apiPath = (path: string) => apiBase + path;

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const global = path === "/session" || path === "/robots" || path === "/selection";
  const response = await fetch(global ? "/api" + path : apiPath(path), {
    ...init,
    headers:
      init.body instanceof FormData
        ? init.headers
        : { "Content-Type": "application/json", ...init.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(
      body.error?.message ||
        (typeof body.detail === "string"
          ? body.detail
          : t("Request failed ({status})", { status: response.status })),
      response.status,
      typeof body.error?.code === "string" ? body.error.code : undefined,
    );
  }
  return response.json();
}
export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
export const evidence = (sha: string) => apiPath("/evidence/" + encodeURIComponent(sha));
export const when = (date: string) =>
  new Date(date).toLocaleString(getLocale() === "vi" ? "vi-VN" : "en-GB", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
export const timeOf = (date: string) =>
  new Date(date).toLocaleTimeString(getLocale() === "vi" ? "vi-VN" : "en-GB", { hour12: false });
