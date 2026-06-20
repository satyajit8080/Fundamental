// Admin panel API client. Holds the session token in memory + sessionStorage
// (so a refresh keeps you logged in, but closing the tab ends the session).
// All admin writes send the token as a Bearer header.
import type { KeysStatus, SiteMetadata } from "@/types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
const TOKEN_KEY = "optionscope_admin_token";

export function getAdminToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}
export function setAdminToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}
export function clearAdminToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

class AdminApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function adminRequest<T>(path: string, options: RequestInit = {}, auth = true): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(options.headers as Record<string, string>) };
  if (auth) {
    const token = getAdminToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* keep statusText */
    }
    if (res.status === 401) clearAdminToken();
    throw new AdminApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const adminApi = {
  status: () => adminRequest<{ enabled: boolean }>("/api/admin/status", {}, false),

  login: async (username: string, password: string) => {
    const res = await adminRequest<{ token: string }>(
      "/api/admin/login",
      { method: "POST", body: JSON.stringify({ username, password }) },
      false,
    );
    setAdminToken(res.token);
    return res;
  },

  getKeys: () => adminRequest<KeysStatus>("/api/admin/keys"),

  setKey: (field: string, value: string) =>
    adminRequest<KeysStatus>(`/api/admin/keys/${field}`, { method: "PUT", body: JSON.stringify({ value }) }),

  removeKey: (field: string) =>
    adminRequest<KeysStatus>(`/api/admin/keys/${field}`, { method: "DELETE" }),

  getMetadata: () => adminRequest<SiteMetadata>("/api/admin/metadata"),

  setMetadata: (meta: Partial<SiteMetadata>) =>
    adminRequest<SiteMetadata>("/api/admin/metadata", { method: "PUT", body: JSON.stringify(meta) }),

  changePassword: (current_password: string, new_password: string) =>
    adminRequest<{ ok: boolean }>("/api/admin/password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),
};

export { AdminApiError };
