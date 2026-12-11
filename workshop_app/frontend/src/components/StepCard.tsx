import { useState, type ReactNode } from "react";
import { Play, ExternalLink, CheckCircle2, XCircle, AlertCircle, Loader2, Check, Circle, Ban, ChevronDown } from "lucide-react";
import { api, stepOutcome, unmetDependencies, type Step, type TestResult, type ProgressMap } from "@/lib/api";
import { cn } from "@/lib/cn";
import { shortTitle } from "@/lib/text";
import McpDiagram from "@/components/McpDiagram";
import Markdown from "@/components/Markdown";
import ResultDetail from "@/components/ResultDetail";
import OutcomeControls from "@/components/OutcomeControls";
import EvidenceNotes from "@/components/EvidenceNotes";

type Saved = ProgressMap[string] | null;

// Diagrams a step can opt into with `visual: <key>` in config/steps.yaml or
// config/accelerators.yaml. Keeping the registry here means content stays in YAML while the
// rendering stays typed - an unknown key renders nothing rather than breaking the page.
const VISUALS: Record<string, ReactNode> = {
  mcp_planes: <McpDiagram />,
};

// Color-coded kind badges (concept/try-it/manual/verify).
const BADGES = {
  concept: { label: "CONCEPT", cls: "bg-[#E7F1FC] text-[#0B5FA5]" },
  action: { label: "TRY IT", cls: "bg-[#E6F4EA] text-[#1E7E34]" },
  manual: { label: "MANUAL (UI)", cls: "bg-[#FDF3E0] text-[#B7791F]" },
  verify: { label: "VERIFY", cls: "bg-navy/5 text-navy" },
} as const;

function Badge({ kind }: { kind: keyof typeof BADGES }) {
  const b = BADGES[kind];
  return <span className={cn("rounded px-2 py-0.5 text-[11px] font-semibold", b.cls)}>{b.label}</span>;
}

// Tier pill (mandatory/recommended/optional) shown in the collapsed header so the room can scan
// what it must do versus what is nice to have. Matches the debrief ask for clear designations.
const TIERS = {
  mandatory: "bg-lava/10 text-lava",
  recommended: "bg-[#E7F1FC] text-[#0B5FA5]",
  optional: "bg-navy/5 text-navy-300",
} as const;

function TierBadge({ tier }: { tier: keyof typeof TIERS }) {
  return (
    <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide", TIERS[tier])}>
      {tier}
    </span>
  );
}

export default function StepCard({
  index,
  pillarId,
  groupTitle,
  step,
  saved,
  progress,
  stepTitles,
  onProgressChange,
}: {
  index: number;
  pillarId: string;
  /** The pillar/accelerator title, used to strip a redundant "<group>: " prefix from the step title. */
  groupTitle?: string;
  step: Step;
  saved: Saved;
  /** Full progress map + a cross-pillar id->title lookup, for the dependency banner. */
  progress: ProgressMap;
  stepTitles: Record<string, string>;
  onProgressChange: () => void;
}) {
  const [running, setRunning] = useState<null | "action" | "verify">(null);
  const [result, setResult] = useState<TestResult | null>(saved?.last_result ?? null);
  // Collapsed by default: the room scans a clean one-line-per-step list, then opens the step it
  // is working on to reveal the concept, Try-It/Verify, and results.
  const [open, setOpen] = useState(false);
  const status = saved?.status ?? "not_started";
  // Achieved = Try-It passed OR hand-marked done; `na` = marked not-applicable.
  const { done: achieved, na } = stepOutcome(saved);

  async function run(kind: "action" | "verify", test: string) {
    setRunning(kind);
    try {
      const res = await api.runTest({ test, step_id: step.id, pillar_id: pillarId, kind });
      setResult(res);
    } catch (e) {
      setResult({ ok: false, summary: String(e) });
    } finally {
      setRunning(null);
      onProgressChange();
    }
  }

  // A step that ran but proved nothing (a guided UI action, or telemetry with no data yet)
  // must not look complete - that is the difference between an honest workshop record and
  // a green wall of checks.
  const actionRequired = status === "action_required";

  // Prerequisites not yet done. Surfaced as a warn-but-allow banner: the room may have set the
  // dependency up out-of-band, so Try-It stays live - we flag the likely cause of a failure
  // before it happens rather than blocking. Suppressed once this step is itself achieved.
  const blockedBy = achieved ? [] : unmetDependencies(step, progress, stepTitles);

  return (
    <div className={cn("rounded-2xl border bg-white", achieved ? "border-navy/25" : "border-navy/10")}>
      {/* Collapsed header - one line per step: status · title · Done/N/A · expand. The title and
          chevron toggle the disclosure; the outcome chips act on their own and never toggle. */}
      <div className="flex items-center gap-3 p-4">
        <span
          className={cn(
            "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border",
            achieved ? "border-navy bg-navy text-white" : "border-navy/20 bg-navy/[0.02] text-navy-300",
          )}
          title={achieved ? "Achieved" : na ? "Marked N/A" : "Not done yet - set the outcome"}
        >
          {achieved ? (
            <Check className="h-4 w-4" strokeWidth={3} />
          ) : na ? (
            <Ban className="h-3.5 w-3.5" />
          ) : (
            <Circle className="h-3.5 w-3.5" />
          )}
        </span>

        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="flex min-w-0 flex-1 items-center gap-2 text-left"
        >
          <span className="shrink-0 text-xs font-semibold tabular-nums text-navy-300">{index}.</span>
          <span className="truncate text-[13px] font-semibold text-navy">{shortTitle(step.title, groupTitle)}</span>
          {step.tier && <TierBadge tier={step.tier} />}
          {actionRequired && (
            <span className="shrink-0 rounded bg-[#FDF3E0] px-1.5 py-0.5 text-[10px] font-semibold text-[#B7791F]">
              ACTION NEEDED
            </span>
          )}
          {step.coming_soon && (
            <span className="shrink-0 rounded-full bg-navy/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-navy">
              Coming soon
            </span>
          )}
          {blockedBy.length > 0 && (
            <span
              className="shrink-0 rounded bg-[#FDF3E0] px-1.5 py-0.5 text-[10px] font-semibold text-[#B7791F]"
              title={`Needs first: ${blockedBy.map((d) => d.title).join(", ")}`}
            >
              NEEDS SETUP
            </span>
          )}
        </button>

        <div className="hidden shrink-0 sm:block">
          <OutcomeControls stepId={step.id} pillarId={pillarId} saved={saved} onChange={onProgressChange} />
        </div>

        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          aria-label={open ? "Collapse step" : "Expand step"}
          className="shrink-0 rounded-full p-1 text-navy-300 hover:bg-navy/5 hover:text-navy"
        >
          <ChevronDown className={cn("h-5 w-5 transition-transform", open && "rotate-180")} />
        </button>
      </div>

      {/* Detail - revealed on expand. Everything that used to be always-on lives here now. */}
      {open && (
        <div className="border-t border-navy/[0.07] px-4 pb-5 pt-4">
          {step.outcome && (
            <p className="mb-4 text-sm leading-relaxed text-muted">{step.outcome}</p>
          )}

          {/* On phones the outcome chips can't fit the collapsed row, so surface them here too. */}
          <div className="mb-4 flex items-center gap-x-3 sm:hidden">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-navy-300">Outcome</span>
            <OutcomeControls stepId={step.id} pillarId={pillarId} saved={saved} onChange={onProgressChange} />
          </div>

          {/* Concept */}
          {step.concept && (
            <div className="mb-4 rounded-xl bg-oat p-4">
              <div className="mb-1.5">
                <Badge kind="concept" />
              </div>
              <Markdown text={step.concept.trim()} compact />
            </div>
          )}

          {/* Optional diagram, named by `visual:` in the step config. Some concepts are
              structural and a paragraph cannot carry them. */}
          {step.visual && <div className="mb-4">{VISUALS[step.visual] ?? null}</div>}

          {/* Dependency warning: this step reads something an earlier step sets up. Warn, don't
              block - the Try-It below stays enabled in case it was arranged out-of-band. */}
          {blockedBy.length > 0 && (
            <div className="mb-4 flex items-start gap-2 rounded-xl border border-[#B7791F]/30 bg-[#FDF3E0]/60 p-3 text-xs leading-relaxed text-navy">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#B7791F]" />
              <span>
                <span className="font-semibold">Do this first:</span>{" "}
                {blockedBy.map((d) => d.title).join(", ")}. You can still run the step below if it
                is already set up.
              </span>
            </div>
          )}

          {/* Where to run it - names the surface (this app / AI Gateway UI / Account console) so
              no one runs a step in the wrong place (e.g. a query in Genie by mistake). */}
          {step.where && (
            <p className="mb-2 text-xs text-muted">
              <span className="font-semibold text-navy">Run in:</span> {step.where}
            </p>
          )}
          {step.duration_minutes && <p className="mb-3 text-xs text-muted">Allow about {step.duration_minutes} minutes{step.stage === "extension" ? " (optional extension)" : ""}.</p>}

          <EvidenceNotes stepId={step.id} pillarId={pillarId} notes={saved?.notes} onChange={onProgressChange} />

          {/* Actions row: manual deep-link, Try-It, Verify */}
          <div className="flex flex-wrap items-center gap-2">
            {step.manual?.url && (
              <a
                href={step.manual.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-full border border-[#B7791F]/30 bg-[#FDF3E0] px-4 py-2 text-sm font-semibold text-[#B7791F] hover:border-[#B7791F]/60"
              >
                <Badge kind="manual" /> {step.manual.label} <ExternalLink className="h-3.5 w-3.5" />
              </a>
            )}
            {step.action?.test && (
              <button
                onClick={() => run("action", step.action!.test!)}
                disabled={running !== null}
                className="inline-flex items-center gap-2 rounded-full bg-navy px-4 py-2 text-sm font-semibold text-white hover:bg-navy-700 disabled:opacity-40"
              >
                {running === "action" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                {step.action.label}
              </button>
            )}
            {step.verify?.test && (
              <button
                onClick={() => run("verify", step.verify!.test!)}
                disabled={running !== null}
                className="inline-flex items-center gap-2 rounded-full border border-navy/20 px-4 py-2 text-sm font-semibold text-navy hover:border-navy/50 disabled:opacity-40"
              >
                {running === "verify" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Badge kind="verify" />}
                {step.verify.label}
              </button>
            )}
          </div>

          {/* Result - three states, not two: passed, action needed, failed. */}
          {result && (
            <div
              className={cn(
                "mt-4 rounded-xl border p-4",
                result.status === "action_required"
                  ? "border-[#B7791F]/30 bg-[#FDF3E0]/60"
                  : result.ok
                    ? "border-[#1E7E34]/20 bg-[#E6F4EA]/50"
                    : "border-lava/30 bg-lava/[0.04]",
              )}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                {result.status === "action_required" ? (
                  <AlertCircle className="h-4.5 w-4.5 shrink-0 text-[#B7791F]" />
                ) : result.ok ? (
                  <CheckCircle2 className="h-4.5 w-4.5 shrink-0 text-[#1E7E34]" />
                ) : (
                  <XCircle className="h-4.5 w-4.5 shrink-0 text-lava" />
                )}
                <span className="text-navy">{result.summary}</span>
              </div>
              {/* What this step actually called. Shown so the room can see exactly what the app
                  does to their workspace - the first question a platform team asks. */}
              {result.api && (
                <div className="mt-2.5 flex flex-wrap items-baseline gap-x-2 gap-y-1 text-xs text-muted">
                  <span className="font-semibold uppercase tracking-wider text-[10px]">API</span>
                  <code className="rounded bg-navy/5 px-1.5 py-0.5 text-[11px] text-navy">{result.api}</code>
                  {result.api_index && (
                    <a
                      href={result.api_index}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 underline decoration-navy/20 hover:decoration-navy/60"
                    >
                      reference <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  {result.api_note && <span className="italic">{result.api_note}</span>}
                </div>
              )}
              {result.check_kind && <p className="mt-2 text-xs text-muted">Check type: {result.check_kind}. Confirm the activity outcome separately.</p>}
              {result.detail && Object.keys(result.detail).length > 0 && (
                <ResultDetail detail={result.detail} />
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
