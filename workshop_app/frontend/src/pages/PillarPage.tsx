import { useState } from "react";
import PageHeader from "@/components/PageHeader";
import StepCard from "@/components/StepCard";
import Markdown from "@/components/Markdown";
import { api, scopedSteps, groupCounts, type WorkshopScope, type Pillar, type ProgressMap } from "@/lib/api";

export default function PillarPage({
  pillar,
  scope,
  progress,
  stepTitles,
  onProgressChange,
}: {
  pillar: Pillar;
  scope?: WorkshopScope;
  progress: ProgressMap;
  /** step id -> title, spanning all pillars, for cross-pillar dependency banners. */
  stepTitles: Record<string, string>;
  onProgressChange: () => void;
}) {
  const [showExtensions, setShowExtensions] = useState(false);
  const [error, setError] = useState("");
  const selected = scopedSteps(pillar, progress, scope).filter((s) => s.stage !== "preparation");
  const extensions = pillar.steps.filter((s) => !selected.includes(s) && s.stage !== "preparation");
  const [busy, setBusy] = useState(false);
  async function includeExtension(id: string) {
    if (!scope) return;
    setBusy(true);
    try { await api.setScope({ ...scope,
      accelerator_ids: pillar.quickstart_step_ids ? [...new Set([...scope.accelerator_ids, pillar.id])] : scope.accelerator_ids,
      extension_ids: [...new Set([...scope.extension_ids, id])] }); onProgressChange(); setError(""); }
    catch (e) { setError(String(e)); }
    finally { setBusy(false); }
  }
  const { done, applicable } = groupCounts(selected, progress);
  const pct = applicable ? Math.round((100 * done) / applicable) : 0;

  return (
    <>
      <PageHeader title={pillar.title} lead={pillar.tagline}>
        <div className="mt-6 flex items-center gap-4">
          <div className="h-2 w-full max-w-md overflow-hidden rounded-full bg-navy/10">
            <div className="h-full bg-navy transition-all" style={{ width: `${pct}%` }} />
          </div>
          <span className="text-sm font-semibold tabular-nums text-navy">
            {done}/{applicable}
          </span>
        </div>
      </PageHeader>

      <div className="mx-auto max-w-4xl space-y-3 px-8 py-12 lg:px-14">
        {pillar.duration_minutes && <p className="text-sm text-muted">Quickstart: about {pillar.duration_minutes} minutes. Extra labs take separate time.</p>}
        {pillar.quickstart_body ? <details className="rounded-xl border border-navy/10 p-4" open><summary className="cursor-pointer font-semibold">Numbered quickstart</summary><div className="mt-4"><Markdown text={pillar.quickstart_body} /></div></details>
          : pillar.entry_url && <a className="block font-semibold underline" href={pillar.entry_url} target="_blank" rel="noreferrer">Open the numbered quickstart</a>}
        {pillar.prerequisites && <div className="rounded-xl bg-oat p-4 text-sm"><h2 className="font-semibold">Before you start</h2><ul className="mt-2 list-disc pl-5">{pillar.prerequisites.map((p) => <li key={p}>{p}</li>)}</ul></div>}
        {pillar.quickstart_step_ids && !scope?.accelerator_ids.includes(pillar.id) && <p className="rounded-xl bg-oat p-4 text-sm">Choose this task on Outcomes to include it in your exports. Its checks can run without selecting it.</p>}
        {selected.map((step, i) => (
          <StepCard
            key={step.id}
            index={i + 1}
            pillarId={pillar.id}
            groupTitle={pillar.title}
            step={step}
            saved={progress[step.id] ?? null}
            progress={progress}
            stepTitles={stepTitles}
            onProgressChange={onProgressChange}
          />
        ))}
        {extensions.length > 0 && <section className="pt-5"><button className="font-semibold underline" onClick={() => setShowExtensions(!showExtensions)}>{showExtensions ? "Hide" : "Show"} optional extensions ({extensions.length})</button>
          {showExtensions && <div className="mt-3 space-y-2">{extensions.map((s) => <div key={s.id} className="flex items-center justify-between gap-3 rounded-xl border border-navy/10 p-3 text-sm"><span>{s.title} {s.duration_minutes ? `(${s.duration_minutes} min)` : ""}</span><button disabled={busy || !scope} className="shrink-0 underline" onClick={() => includeExtension(s.id)}>Add to this workshop</button></div>)}</div>}
          {error && <p role="alert">Could not include extension: {error}</p>}
        </section>}
      </div>
    </>
  );
}
