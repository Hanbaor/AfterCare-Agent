const RAW_API_BASE = (import.meta.env.VITE_API_BASE || "").trim().replace(/\/+$/, "");

/** Optional cross-origin backend origin (e.g. https://api.aftercare.ccatelier.top). Blank = same-origin. */
export const API_BASE = RAW_API_BASE;

/** Build an API URL that stays same-origin by default and switches cleanly when VITE_API_BASE is set. */
export function apiUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : "/" + path;
  return RAW_API_BASE ? RAW_API_BASE + normalized : normalized;
}

/** Include cookies for cross-origin API calls when VITE_API_BASE is configured. */
export function apiCredentials(): RequestCredentials | undefined {
  return RAW_API_BASE ? "include" : undefined;
}

/** EventSource init options for cross-origin SSE when VITE_API_BASE is configured. */
export function sseInit(): EventSourceInit | undefined {
  return RAW_API_BASE ? { withCredentials: true } : undefined;
}
