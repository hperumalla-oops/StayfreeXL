let token: string | null = safeGet("sf_token");

function safeGet(k: string): string | null {
  try { return sessionStorage.getItem(k); } catch { return null; }
}
export function safeSet(k: string, v: string | null) {
  try { if (v === null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v); } catch { /* private mode */ }
}
export { safeGet };

export function setToken(t: string | null) { token = t; safeSet("sf_token", t); }
export function getToken() { return token; }

export class ApiError extends Error {
  status: number;
  data: Record<string, unknown> | null;
  constructor(message: string, status: number, data: Record<string, unknown> | null) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

interface Opts { method?: string; json?: unknown; body?: BodyInit; headers?: Record<string, string> }

export async function api<T = unknown>(path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = opts.body;
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }
  let r: Response;
  try {
    r = await fetch(path, { method: opts.method || "GET", headers, body });
  } catch {
    throw new ApiError("Can't reach the server. Check the connection and try again.", 0, null);
  }
  let data: unknown = null;
  try { data = await r.json(); } catch { data = null; }
  if (!r.ok) {
    const d = (data && typeof data === "object" ? data : null) as Record<string, unknown> | null;
    const detail = d && typeof d.detail === "string" ? d.detail : r.statusText || "Request failed";
    throw new ApiError(detail, r.status, d);
  }
  return data as T;
}

export const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);

/** `version` doubles as a cache key for the preview, so pass something that changes on approval too. */
export function printUrl(cid: string, preview: boolean, version?: number | string) {
  const t = encodeURIComponent(token || "");
  return `/consultations/${cid}/print?token=${t}${preview ? `&preview=1&v=${version ?? 0}` : ""}`;
}
