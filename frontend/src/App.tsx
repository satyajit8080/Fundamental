import { useEffect } from "react";
import { Dashboard } from "@/pages/Dashboard";
import { AdminPanel } from "@/pages/AdminPanel";
import { applySiteMetadata } from "@/lib/metadata";

/**
 * Minimal path-based routing (no router library needed for two routes):
 *   /admin            → AdminPanel (login + settings)
 *   everything else   → the dashboard
 *
 * Also fetches the admin-configured site metadata once on load and applies it
 * to the document (title, description, OG/Twitter tags) so changes made in the
 * panel actually show in the browser tab and link-share previews.
 */
export default function App() {
  useEffect(() => {
    applySiteMetadata();
  }, []);

  const path = window.location.pathname.replace(/\/+$/, "");
  if (path === "/admin") {
    return <AdminPanel />;
  }
  return <Dashboard />;
}
