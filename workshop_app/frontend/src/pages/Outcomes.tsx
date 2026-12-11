import { useEffect, useState } from "react";
import { Loader2, Target, ChevronDown } from "lucide-react";
import { api, scopedSteps, groupCounts, stepOutcome, type WorkshopScope, type Pillar, type ProgressMap, type Step } from "@/lib/api";
import PageHeader from "@/components/PageHeader";
import OutcomeControls from "@/components/OutcomeControls";
import ExportPanel from "@/components/ExportPanel";
import EvidenceNotes from "@/components/EvidenceNotes";
import ResetPanel from "@/components/ResetPanel";
import { Pill } from "@/components/ui";
import { cn } from "@/lib/cn";
import { shortTitle } from "@/lib/text";

// The workshop outcomes checklist - every core and accelerator step in one place, checkable on
// its own so the workshop can guide activities even without the interactive Try-It flow. It
// shares the same backing state as the step cards, so ticks sync both ways and feed the export.
export default function Outcomes({
  pillars,
  accelerators,
  progress,
  scope,
  onProgressChange,
}: {
  pillars?: Pillar[];
  accelerators?: Pillar[];
  progress: ProgressMap;
  scope?: WorkshopScope;
  onProgressChange: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selection, setSelection] = useState(scope);
  useEffect(() => { setSelection(scope); }, [scope]);
  async function toggleAccelerator(id: string) {
    const previous = selection ?? scope;
    if (!previous) return;
    const next = { ...previous, accelerator_ids: previous.accelerator_ids.includes(id)
      ? previous.accelerator_ids.filter((s) => s !== id) : [...previous.accelerator_ids, id] };
    setSelection(next);
    setBusy(true);
    setError("");
    try {
      setSelection(await api.setScope(next));
      onProgressChange();
    } catch (e) { setSelection(previous); setError(String(e)); }
    finally { setBusy(false); }
  }

  if (!pillars) {
    return (
      <div className="flex h-screen items-center justify-center text-muted">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Loading outcomes…
      </div>
    );
  }

  const accels = accelerators ?? [];
  const groups = [...pillars, ...accels.filter((a) => selection?.accelerator_ids.includes(a.id))]
    .map((g) => ({ ...g, steps: scopedSteps(g, progress, selection) }));
  let done = 0;
  let applicable = 0;
  let na = 0;
  let poc = 0;
  for (const g of groups) {
    for (const s of g.steps) {
      const o = stepOutcome(progress[s.id]);
      if (o.poc) poc++;
      if (o.na) {
        na++;
        continue;
      }
      applicable++;
      if (o.done) done++;
    }
  }
  const pct = applicable ? Math.round((100 * done) / applicable) : 0;

  return (
    <div>
      <PageHeader
        eyebrow="Track & follow up"
        title="Outcomes"
        lead="Every core and accelerator step in one checklist. Tick Done as you run each activity - you don't have to use the interactive Try-It buttons. Review the evidence and mark Done yourself. These selections sync with the step cards and exports."
      />
      <div className="mx-auto max-w-4xl px-8 py-12 lg:px-14">
        {/* Overall summary */}
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-navy/10 bg-oat p-5">
          <div>
            <div className="text-sm font-semibold text-navy">
              {done} of {applicable} applicable steps achieved ({pct}%)
            </div>
            <div className="mt-0.5 text-xs text-muted">
              A step is achieved when you confirm its outcome and mark it Done. N/A steps are
              excluded from the count. These totals include the readiness activity.
            </div>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {na > 0 && <Pill tone="muted">{na} N/A</Pill>}
            {poc > 0 && <Pill tone="lava">{poc} for POC</Pill>}
          </div>
        </div>

        {/* How to track toward a POC doc for production */}
        <div className="mb-8 rounded-2xl border border-navy/10 bg-white p-6">
          <div className="mb-2 flex items-center gap-2">
            <Target className="h-4.5 w-4.5 text-lava" strokeWidth={2} />
            <h2 className="font-semibold text-navy">Track each item toward a POC doc</h2>
          </div>
          <p className="mb-3 max-w-3xl text-sm leading-relaxed text-muted">
            The workshop records what each activity demonstrates on your workspace. Getting to{" "}
            <span className="font-semibold text-navy">production</span> means turning whatever you
            couldn't finish in the room into a tracked punch list - a{" "}
            <span className="font-semibold text-navy">POC doc</span>. Mark every step as you go:
          </p>
          <ul className="mb-3 max-w-3xl space-y-1.5 text-sm leading-relaxed text-muted">
            <li>
              <span className="font-semibold text-[#1E7E34]">Done</span> - you confirmed this activity against its stated evidence; keep its limitations in your notes.
            </li>
            <li>
              <span className="font-semibold text-navy">N/A</span> - out of scope for this customer;
              drops from the count.
            </li>
            <li>
              <span className="font-semibold text-lava">Add to POC</span> - carry it into the POC doc
              as a production follow-up: something blocked in the room, waiting on an account admin,
              or needing a larger change to land.
            </li>
          </ul>
          <p className="max-w-3xl text-sm leading-relaxed text-muted">
            Export the report below - it lists the selected activities with their
            status, the incomplete items as next steps, and everything flagged for POC. Use that list to plan the additional work and approvals your production rollout needs.
          </p>
        </div>

        {accels.length > 0 && (
          <fieldset className="mb-6 space-y-3 rounded-2xl border border-navy/10 bg-white p-4" disabled={busy || !scope}>
            <legend className="px-2 font-semibold text-navy">Optional follow-up tasks</legend>
            <p className="text-xs text-muted">Select any tasks to include in the checklist and exports. Deselecting a task keeps its saved results.</p>
            {accels.map((a) => <label key={a.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!selection?.accelerator_ids.includes(a.id)} onChange={() => toggleAccelerator(a.id)} />{a.title} {a.duration_minutes ? `(${a.duration_minutes} min)` : ""}</label>)}
            {error && <p role="alert" className="text-sm text-lava">Could not save task selection: {error}</p>}
          </fieldset>
        )}

        <div className="flex flex-col gap-6">
          {groups.map((g) => {
            const c = groupCounts(g.steps, progress);
            return (
              <section key={g.id}>
                <div className="mb-2 flex flex-wrap items-baseline gap-x-3">
                  <h2 className="text-base font-semibold text-navy">{g.title}</h2>
                  <span className="text-xs text-navy-300">
                    {c.done}/{c.applicable}
                  </span>
                </div>
                <div className="overflow-hidden rounded-2xl border border-navy/10 bg-white">
                  {g.steps.map((step, idx) => (
                    <OutcomeRow
                      key={step.id}
                      step={step}
                      groupId={g.id}
                      groupTitle={g.title}
                      saved={progress[step.id] ?? null}
                      onProgressChange={onProgressChange}
                      first={idx === 0}
                    />
                  ))}
                </div>
              </section>
            );
          })}
        </div>

        {/* Export - the POC-doc leave-behind and the machine-readable outcomes, relocated here
            from the Walkthrough so tracking and exporting live in one place. */}
        <div className="mt-10">
          <ExportPanel />
        </div>

        {/* Start over - clears all progress on this deployment. */}
        <ResetPanel onReset={onProgressChange} />
      </div>
    </div>
  );
}

/** One outcome row: a collapsed one-liner (short title · Done/N/A · expand) that opens to reveal
 *  the "We can…" outcome statement. Keeps the checklist scannable while the detail stays a click
 *  away. Shares the same backing state as the step cards via OutcomeControls. */
function OutcomeRow({
  step,
  groupId,
  groupTitle,
  saved,
  onProgressChange,
  first,
}: {
  step: Step;
  groupId: string;
  groupTitle: string;
  saved: ProgressMap[string] | null;
  onProgressChange: () => void;
  first: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className={cn(!first && "border-t border-navy/[0.07]")}>
      <div className="flex items-center gap-3 p-4">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="min-w-0 flex-1 text-left"
        >
          <span className="block truncate text-[13px] font-medium text-navy">{shortTitle(step.title, groupTitle)}</span>
        </button>
        <div className="shrink-0">
          <OutcomeControls stepId={step.id} pillarId={groupId} saved={saved} onChange={onProgressChange} />
        </div>
        {step.outcome && (
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
            aria-label={open ? "Collapse" : "Expand"}
            className="shrink-0 rounded-full p-1 text-navy-300 hover:bg-navy/5 hover:text-navy"
          >
            <ChevronDown className={cn("h-4.5 w-4.5 transition-transform", open && "rotate-180")} />
          </button>
        )}
      </div>
      {open && (
        <div className="px-4 pb-4 text-xs leading-relaxed text-muted"><p>{step.outcome}</p><EvidenceNotes stepId={step.id} pillarId={groupId} notes={saved?.notes} onChange={onProgressChange} /></div>
      )}
    </div>
  );
}

