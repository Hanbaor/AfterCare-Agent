/** Native App (Capacitor / Tauri) Bearer JWT auth bridge with transparent web cookie fallback. */

const ACCESS_KEY = "ccshop_access_token";
const REFRESH_KEY = "ccshop_refresh_token";
const DEFAULT_REMOTE_API = "https://aftercare.ccatelier.top";

declare global {
  interface Window {
    __TAURI__?: unknown;
    __TAURI_INTERNALS__?: unknown;
    Capacitor?: { isNativePlatform?: () => boolean };
  }
}

export function isNativeShell(): boolean {
  if (typeof window === "undefined") return false;
  if (window.__TAURI_INTERNALS__ || window.__TAURI__) return true;
  if (window.Capacitor?.isNativePlatform?.()) return true;
  const proto = window.location.protocol;
  if (proto === "capacitor:" || proto === "tauri:" || proto === "file:") return true;
  if (import.meta.env.VITE_NATIVE_AUTH === "1") return true;
  return false;
}

export function apiBase(): string {
  const configured = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/+$/, "");
  if (configured) return configured;
  if (isNativeShell() && window.location.origin !== DEFAULT_REMOTE_API) {
    return DEFAULT_REMOTE_API;
  }
  return "";
}

export function apiUrl(path: string): string {
  const clean = path.startsWith("/") ? path : "/api/" + path;
  return apiBase() + clean;
}

export function getAccessToken(): string | null {
  try {
    return localStorage.getItem(ACCESS_KEY);
  } catch {
    return null;
  }
}

export function getRefreshToken(): string | null {
  try {
    return localStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

export function saveTokens(access: string, refresh: string) {
  try {
    localStorage.setItem(ACCESS_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  } catch {}
}

export function clearTokens() {
  try {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  } catch {}
}

let inflightRefresh: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const res = await fetch(apiUrl("/api/v1/auth/refresh"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) {
        clearTokens();
        return null;
      }
      const data = await res.json();
      if (data.access_token && data.refresh_token) {
        saveTokens(data.access_token, data.refresh_token);
        return data.access_token as string;
      }
      clearTokens();
      return null;
    } catch {
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function nativeLogin(
  name: string,
  password: string,
  shop = "mall",
): Promise<void> {
  const res = await fetch(apiUrl("/api/v1/auth/token"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      password,
      shop,
      device_name: navigator.userAgent.slice(0, 72),
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw Object.assign(new Error(String(data.detail ?? "登录失败")), {
      status: res.status,
    });
  }
  saveTokens(data.access_token, data.refresh_token);
}

export async function nativeLogout(): Promise<void> {
  const refresh = getRefreshToken();
  clearTokens();
  if (!refresh) return;
  try {
    await fetch(apiUrl("/api/v1/auth/revoke"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
  } catch {}
}

export async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const url = apiUrl(path);
  if (!isNativeShell()) {
    return fetch(url, init);
  }
  const makeHeaders = (token: string | null) => {
    const h = new Headers(init.headers);
    if (token) h.set("Authorization", "Bearer " + token);
    return h;
  };
  let token = getAccessToken();
  if (!token && getRefreshToken()) {
    token = await refreshAccessToken();
  }
  let res = await fetch(url, { ...init, headers: makeHeaders(token) });
  if (res.status === 401 && getRefreshToken()) {
    const next = await refreshAccessToken();
    if (next) {
      res = await fetch(url, { ...init, headers: makeHeaders(next) });
    }
  }
  return res;
}
