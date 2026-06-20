import { useEffect, useState } from "react";
import { adminApi, getAdminToken, clearAdminToken } from "@/api/adminClient";
import type { KeysStatus, SiteMetadata } from "@/types";

// Friendly labels + help text for each editable key.
const KEY_META: Record<string, { label: string; help: string; secret: boolean; placeholder: string }> = {
  dhan_access_token: {
    label: "Dhan Access Token",
    help: "Your Dhan API JWT token. Required for live market data.",
    secret: true,
    placeholder: "eyJ0eXAiOiJKV1Qi…",
  },
  dhan_client_id: {
    label: "Dhan Client ID",
    help: "Your Dhan client / user ID.",
    secret: false,
    placeholder: "1100XXXXXX",
  },
  openrouter_api_key: {
    label: "OpenRouter API Key",
    help: "Enables the AI Market Brief. Leave empty / remove to disable it.",
    secret: true,
    placeholder: "sk-or-…",
  },
  openrouter_model: {
    label: "OpenRouter Model",
    help: "Which model generates the brief (e.g. anthropic/claude-3.5-haiku).",
    secret: false,
    placeholder: "anthropic/claude-3.5-haiku",
  },
};

export function AdminPanel() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [loggedIn, setLoggedIn] = useState(!!getAdminToken());

  useEffect(() => {
    adminApi
      .status()
      .then((s) => setEnabled(s.enabled))
      .catch(() => setEnabled(false));
  }, []);

  if (enabled === null) {
    return <Centered>Loading…</Centered>;
  }
  if (!enabled) {
    return (
      <Centered>
        <div className="panel p-6 max-w-md text-center">
          <h1 className="text-lg font-semibold mb-2">Admin panel not configured</h1>
          <p className="text-sm text-text-muted">
            Set <code className="text-accent">ADMIN_PASSWORD</code> in the backend environment to enable the admin
            panel, then restart the backend.
          </p>
        </div>
      </Centered>
    );
  }

  if (!loggedIn) {
    return <LoginScreen onSuccess={() => setLoggedIn(true)} />;
  }

  return <Dashboard onLogout={() => { clearAdminToken(); setLoggedIn(false); }} />;
}

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="min-h-screen flex items-center justify-center p-4">{children}</div>;
}

// ---- Login ----------------------------------------------------------------

function LoginScreen({ onSuccess }: { onSuccess: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await adminApi.login(username, password);
      onSuccess();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Centered>
      <div className="panel p-6 w-full max-w-sm">
        <div className="flex items-center gap-2 mb-5">
          <div className="w-7 h-7 rounded-md bg-accent/15 border border-accent/30 flex items-center justify-center text-accent font-mono font-bold text-sm">
            Ω
          </div>
          <h1 className="font-semibold">OptionScope Admin</h1>
        </div>

        <label className="block text-xs text-text-muted mb-1">Username</label>
        <input
          className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm mb-3 outline-none focus:border-accent"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
        />

        <label className="block text-xs text-text-muted mb-1">Password</label>
        <input
          type="password"
          className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm mb-4 outline-none focus:border-accent"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          autoComplete="current-password"
        />

        {error && <div className="text-sm text-bearish mb-3">{error}</div>}

        <button
          onClick={submit}
          disabled={busy || !username || !password}
          className="w-full bg-accent text-bg font-medium rounded-lg py-2 text-sm disabled:opacity-50"
        >
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </div>
    </Centered>
  );
}

// ---- Logged-in dashboard --------------------------------------------------

function Dashboard({ onLogout }: { onLogout: () => void }) {
  return (
    <div className="min-h-screen">
      <header className="border-b border-surface-border bg-bg/95 sticky top-0 z-10">
        <div className="max-w-3xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-md bg-accent/15 border border-accent/30 flex items-center justify-center text-accent font-mono font-bold text-sm">
              Ω
            </div>
            <span className="font-semibold">OptionScope Admin</span>
          </div>
          <div className="flex items-center gap-3">
            <a href="/" className="text-sm text-text-muted hover:text-text-primary">← Back to app</a>
            <button onClick={onLogout} className="text-sm text-bearish hover:underline">Sign out</button>
          </div>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-4 py-6 space-y-6">
        <KeysSection />
        <MetadataSection />
        <PasswordSection />
      </main>
    </div>
  );
}

// ---- API Keys section -----------------------------------------------------

function KeysSection() {
  const [keys, setKeys] = useState<KeysStatus | null>(null);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => adminApi.getKeys().then(setKeys).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const save = async (field: string) => {
    setMsg(null); setError(null);
    try {
      const updated = await adminApi.setKey(field, edits[field] ?? "");
      setKeys(updated);
      setEdits((p) => ({ ...p, [field]: "" }));
      setMsg(`${KEY_META[field].label} updated. Takes effect immediately.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save");
    }
  };

  const remove = async (field: string) => {
    setMsg(null); setError(null);
    try {
      const updated = await adminApi.removeKey(field);
      setKeys(updated);
      setMsg(`${KEY_META[field].label} removed (now falls back to the server's .env value, if any).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to remove");
    }
  };

  return (
    <section className="panel p-5">
      <h2 className="font-semibold mb-1">API Keys</h2>
      <p className="text-sm text-text-faint mb-4">
        Changes take effect immediately — no restart needed. Keys are stored securely and only shown masked.
      </p>

      {msg && <div className="text-sm text-bullish mb-3">{msg}</div>}
      {error && <div className="text-sm text-bearish mb-3">{error}</div>}

      <div className="space-y-5">
        {Object.entries(KEY_META).map(([field, meta]) => {
          const status = keys?.[field];
          return (
            <div key={field} className="border-b border-surface-border/60 pb-5 last:border-0 last:pb-0">
              <div className="flex items-center justify-between mb-1">
                <label className="text-sm font-medium">{meta.label}</label>
                {status && (
                  <span className={`text-[11px] px-2 py-0.5 rounded-full ${
                    status.source === "panel" ? "bg-bullish-soft text-bullish"
                    : status.source === "env" ? "bg-surface-2 text-text-muted"
                    : "bg-bearish-soft text-bearish"
                  }`}>
                    {status.source === "panel" ? "set via panel" : status.source === "env" ? "from .env" : "not set"}
                  </span>
                )}
              </div>
              <p className="text-xs text-text-faint mb-2">{meta.help}</p>

              {status?.is_set && (
                <div className="text-xs text-text-muted mb-2 font-mono">
                  Current: {meta.secret ? status.masked : status.masked || "—"}
                </div>
              )}

              <div className="flex gap-2">
                <input
                  type={meta.secret ? "password" : "text"}
                  placeholder={meta.placeholder}
                  value={edits[field] ?? ""}
                  onChange={(e) => setEdits((p) => ({ ...p, [field]: e.target.value }))}
                  className="flex-1 bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent font-mono"
                />
                <button
                  onClick={() => save(field)}
                  disabled={!edits[field]}
                  className="bg-accent text-bg font-medium rounded-lg px-4 py-2 text-sm disabled:opacity-40"
                >
                  Save
                </button>
                {status?.source === "panel" && (
                  <button
                    onClick={() => remove(field)}
                    className="border border-surface-border text-text-muted hover:text-bearish hover:border-bearish/40 rounded-lg px-3 py-2 text-sm"
                  >
                    Remove
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

// ---- Site metadata section ------------------------------------------------

const META_FIELDS: { key: keyof SiteMetadata; label: string; help: string; textarea?: boolean }[] = [
  { key: "site_name", label: "Site name", help: "Short brand name." },
  { key: "title", label: "Page title", help: "Shows in the browser tab and as the Google search-result headline." },
  { key: "description", label: "Meta description", help: "The grey summary text under the title in Google results.", textarea: true },
  { key: "og_title", label: "Social share title", help: "Title shown when the link is shared (WhatsApp, Twitter, etc.)." },
  { key: "og_description", label: "Social share description", help: "Description shown in the share preview.", textarea: true },
  { key: "og_image", label: "Social share image URL", help: "Absolute URL of the preview image (1200×630 recommended)." },
];

function MetadataSection() {
  const [meta, setMeta] = useState<SiteMetadata | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { adminApi.getMetadata().then(setMeta).catch((e) => setError(e.message)); }, []);

  const save = async () => {
    if (!meta) return;
    setMsg(null); setError(null);
    try {
      const updated = await adminApi.setMetadata(meta);
      setMeta(updated);
      setMsg("Site metadata saved. New visitors and link shares will use it.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save");
    }
  };

  if (!meta) return <section className="panel p-5"><h2 className="font-semibold">Site Metadata</h2><p className="text-sm text-text-faint mt-2">Loading…</p></section>;

  return (
    <section className="panel p-5">
      <h2 className="font-semibold mb-1">Site Metadata (SEO &amp; sharing)</h2>
      <p className="text-sm text-text-faint mb-4">
        Controls the page title, search-result description, and link-share preview. These are the on-page metadata
        fields that apply to this dashboard.
      </p>

      {msg && <div className="text-sm text-bullish mb-3">{msg}</div>}
      {error && <div className="text-sm text-bearish mb-3">{error}</div>}

      <div className="space-y-4">
        {META_FIELDS.map(({ key, label, help, textarea }) => (
          <div key={key}>
            <label className="text-sm font-medium block mb-1">{label}</label>
            <p className="text-xs text-text-faint mb-1.5">{help}</p>
            {textarea ? (
              <textarea
                rows={2}
                value={meta[key]}
                onChange={(e) => setMeta({ ...meta, [key]: e.target.value })}
                className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent resize-y"
              />
            ) : (
              <input
                value={meta[key]}
                onChange={(e) => setMeta({ ...meta, [key]: e.target.value })}
                className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent"
              />
            )}
          </div>
        ))}
      </div>

      <button onClick={save} className="mt-4 bg-accent text-bg font-medium rounded-lg px-4 py-2 text-sm">
        Save metadata
      </button>
    </section>
  );
}

// ---- Password section -----------------------------------------------------

function PasswordSection() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setMsg(null); setError(null);
    try {
      await adminApi.changePassword(current, next);
      setMsg("Password changed.");
      setCurrent(""); setNext("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to change password");
    }
  };

  return (
    <section className="panel p-5">
      <h2 className="font-semibold mb-1">Change Password</h2>
      <p className="text-sm text-text-faint mb-4">Update the admin password (minimum 8 characters).</p>

      {msg && <div className="text-sm text-bullish mb-3">{msg}</div>}
      {error && <div className="text-sm text-bearish mb-3">{error}</div>}

      <div className="space-y-3 max-w-sm">
        <input
          type="password" placeholder="Current password" value={current}
          onChange={(e) => setCurrent(e.target.value)}
          className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent"
        />
        <input
          type="password" placeholder="New password" value={next}
          onChange={(e) => setNext(e.target.value)}
          className="w-full bg-surface-2 border border-surface-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent"
        />
        <button
          onClick={save} disabled={!current || !next}
          className="bg-accent text-bg font-medium rounded-lg px-4 py-2 text-sm disabled:opacity-40"
        >
          Change password
        </button>
      </div>
    </section>
  );
}
