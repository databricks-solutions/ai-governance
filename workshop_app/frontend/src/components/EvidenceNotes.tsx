import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function EvidenceNotes({ stepId, pillarId, notes, onChange }: {
  stepId: string; pillarId: string; notes?: string | null; onChange: () => void;
}) {
  const [draft, setDraft] = useState(notes ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { setDraft(notes ?? ""); }, [stepId, notes]);
  async function save() {
    setBusy(true); setError("");
    try { await api.setNotes({ step_id: stepId, pillar_id: pillarId, notes: draft }); onChange(); }
    catch (e) { setError(String(e)); }
    finally { setBusy(false); }
  }
  return <div className="mt-4 space-y-2">
    <label className="block text-xs font-semibold text-navy">Evidence and next actions
      <textarea className="mt-1 block w-full rounded-lg border border-navy/20 bg-white p-3 text-sm font-normal" rows={3} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Record what the result proves, the identity and time, or a blocker and its owner. Omit credentials." />
    </label>
    <button className="text-xs font-semibold underline disabled:opacity-50" disabled={busy || draft === (notes ?? "")} onClick={save}>{busy ? "Saving…" : "Save notes"}</button>
    {draft !== (notes ?? "") && <span className="ml-3 text-xs text-muted">Unsaved notes: save before navigating or exporting.</span>}
    {error && <p role="alert" className="text-xs text-lava">Could not save notes: {error}</p>}
  </div>;
}
