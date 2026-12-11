import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function StorageStatus({ revision, onRetry }: { revision: unknown; onRetry: () => void }) {
  const [status, setStatus] = useState<{ state: string; last_saved_at: string | null }>();
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    api.storage().then((value) => { if (active) setStatus(value); })
      .catch(() => { if (active) setStatus({ state: "unknown", last_saved_at: null }); });
    return () => { active = false; };
  }, [revision]);
  async function retry() {
    setBusy(true);
    try { setStatus(await api.retryStorage()); onRetry(); }
    catch { setStatus({ state: "unknown", last_saved_at: null }); }
    finally { setBusy(false); }
  }
  if (!status || status.state === "loaded" || status.state === "saved") return null;
  const failed = status.state === "unavailable" || status.state === "unknown";
  return <div role={failed ? "alert" : "status"} className="border-b border-navy/10 bg-oat px-6 py-3 text-sm text-navy">
    <p>{status.state === "new" ? "Progress storage is ready for its first save. Confirm a result or save a note, then check again."
      : "The app cannot confirm saved progress. Keep this page open and download outcomes before leaving. Ask the app owner to check volume access and logs."}</p>
    {status.last_saved_at && <p className="mt-1 text-xs">Last successful save: {new Date(status.last_saved_at).toLocaleString()}.</p>}
    {failed && <button className="mt-2 font-semibold underline disabled:opacity-50" disabled={busy} onClick={retry}>{busy ? "Retrying…" : "Retry progress storage"}</button>}
  </div>;
}
