"""The Unity Gateway box (Tab 2).

A question (predefined or free-text) enters the gateway; the customer picks 2-3
candidate models and ticks the governance features they want applied. The router
classifies the question's complexity and sends it to the CHEAPEST selected model
whose tier clears the bar (else the most capable one selected), then reports the
model, the cost, and how it routed - the $$$ story, over the customer's own set.

Deterministic by design (no random failover), so the routed model and cost are
predictable in front of a customer.
"""
from __future__ import annotations

import os
import re
import threading
import time

from . import compare, compress, judge, models, routing, smartrouting
from . import guardrails as _guard

# SOURCE OF TRUTH for rate limits and fallbacks is the Unity Gateway MODEL SERVICE:
# `config.rate_limits` (a 429 from the gateway) and `config.routing.fallback.destinations`
# (the gateway retries the next destination itself, visible in
# system.ai_gateway.usage.routing_information.attempts). The app-side versions below are
# DEMOTED to explicitly-labelled fallbacks:
#   - demo mode: they simulate the behaviour offline so the story still shows on stage;
#   - live mode: OFF unless FINOPS_APP_RATE_LIMIT=true / FINOPS_APP_FALLBACK=true (for a
#     workspace that can't configure the model service yet).


def app_rate_limit_enabled(demo: bool) -> bool:
    """App-side pre-check rate limiter: demo simulation, or explicit live opt-in."""
    return demo or os.environ.get("FINOPS_APP_RATE_LIMIT", "").strip().lower() in ("1", "true", "yes", "on")


def app_fallback_enabled(demo: bool) -> bool:
    """App-side fallback chain: demo simulation, or explicit live opt-in."""
    return demo or os.environ.get("FINOPS_APP_FALLBACK", "").strip().lower() in ("1", "true", "yes", "on")


# APP-SIDE FALLBACK rate limiter: in-process per-user sliding window, one per replica.
# Non-authoritative (see above). Users idle for a full window are swept out (at most
# once a minute) so the map stays bounded by recently-active users.
_RL: dict[str, list[float]] = {}
_RL_LOCK = threading.Lock()
_RL_LAST_SWEEP = 0.0


def _rate_check(user: str, per_min: int) -> tuple[bool, int]:
    """Record a request for `user` and report (allowed, count_in_last_minute). Refuses
    (allowed=False) once the last-60s count would exceed per_min."""
    global _RL_LAST_SWEEP
    now = time.time()
    with _RL_LOCK:
        if now - _RL_LAST_SWEEP >= 60:
            for u in [u for u, ts in _RL.items() if not ts or ts[-1] < now - 60]:
                del _RL[u]
            _RL_LAST_SWEEP = now
        win = [t for t in _RL.get(user, []) if t >= now - 60]
        if len(win) >= per_min:
            _RL[user] = win
            return False, len(win)
        win.append(now)
        _RL[user] = win
        return True, len(win)

# Governance features shown as ticks in the box. `feature` maps to the config
# panel; `label` is display text; `category` colours the tick.
# Rate limits / fallbacks / inference tables are Unity Gateway model-service config;
# access control is the UC EXECUTE grant on the service; guardrails are service policies
# (Beta) on Unity Gateway, with the app's own PII/keyword scan as an app-side layer.
# Usage tracking is automatic for model services, so it is not a tick.
FEATURES = [
    {"id": "rate-limits", "label": "Rate limits", "feature": "rate-limits"},
    {"id": "guardrails", "label": "AI guardrails", "feature": "guardrails"},
    {"id": "access-control", "label": "Access control", "feature": "access-control"},
    {"id": "inference-tables", "label": "Inference tables", "feature": "inference-tables"},
    {"id": "fallbacks", "label": "Fallbacks", "feature": "fallbacks"},
]

# Who enforces each tick - shown in the trace so Unity Gateway-enforced controls are
# never confused with app-enforced ones.
ENFORCED_BY = {
    "rate-limits": "Unity Gateway model-service rate limits (app pre-check only as a labelled fallback)",
    "guardrails": "app-side PII/keyword scan (Unity Gateway service policies are Beta)",
    "access-control": "Unity Catalog EXECUTE grant on the model service + app tier filter",
    "inference-tables": "Unity Gateway model-service inference table",
    "fallbacks": "Unity Gateway model-service fallback destinations",
}

_RANK = {"small-oss": 0, "large-oss": 1, "frontier": 2}
_VALID_TIERS = set(_RANK)
# User-facing size-category labels (surface in the routing receipt's requiredTierLabel).
_TIER_LABEL = {"small-oss": "Small", "large-oss": "Medium", "frontier": "Complex"}


def required_tier(complexity: int) -> str:
    th = routing.load_config()["policy"]["thresholds"]
    if complexity < th["small_max"]:
        return "small-oss"
    if complexity < th["large_max"]:
        return "large-oss"
    return "frontier"


# Words a customer might use in free-text criteria, mapped to a tier.
_TIER_WORDS = [
    ("small-oss", "small oss"), ("small-oss", "small"), ("small-oss", "simple"),
    ("small-oss", "cheap"), ("small-oss", "trivial"), ("small-oss", "basic"),
    ("large-oss", "large oss"), ("large-oss", "large"), ("large-oss", "medium"),
    ("large-oss", "standard"), ("large-oss", "mid"), ("large-oss", "moderate"),
    ("frontier", "frontier"), ("frontier", "complex"), ("frontier", "hard"),
    ("frontier", "flagship"), ("frontier", "premium"), ("frontier", "advanced"),
]
# Filler words dropped from the left (keyword) side of a criteria line.
_FILLER = {"route", "send", "put", "anything", "any", "about", "questions", "question",
           "prompts", "prompt", "the", "a", "an", "to", "for", "with", "that", "is", "are",
           "on", "of", "everything", "else", "otherwise", "default"}


def _tier_from_phrase(s: str) -> str | None:
    s = s.lower()
    for tier, word in _TIER_WORDS:
        if word in s:
            return tier
    return None


def parse_criteria(text: str | None) -> list[tuple[list[str], str]]:
    """Parse the customer's free-text routing criteria into (keywords, tier) rules.

    Handles lines like "code, sql -> small", "finance, valuation => complex",
    "route legal to frontier". The tier is inferred from tier words on the right
    (small/medium/complex, small oss/large oss/frontier, cheap/standard/flagship).
    Anything unparseable is skipped, so a prompt with no keyword match falls back
    to the complexity bands."""
    rules: list[tuple[list[str], str]] = []
    for raw in re.split(r"[\n;]+", text or ""):
        line = raw.strip()
        if not line:
            continue
        parts = re.split(r"->|=>|→|:", line, maxsplit=1)
        if len(parts) == 2:
            left, right = parts
        else:  # "route X to <tier>" - split on the LAST " to "
            m = list(re.finditer(r"\bto\b", line, re.I))
            if not m:
                continue
            left, right = line[: m[-1].start()], line[m[-1].end():]
        tier = _tier_from_phrase(right)
        if not tier:
            continue
        kws = []
        for phrase in re.split(r"[,/]|\band\b|\bor\b", left):
            # Strip leading/trailing filler words but keep multi-word phrases
            # like "credit card" intact.
            words = [w for w in re.split(r"\s+", phrase.strip().lower()) if w]
            while words and words[0] in _FILLER:
                words.pop(0)
            while words and words[-1] in _FILLER:
                words.pop()
            k = " ".join(words)
            if k and k not in _FILLER:
                kws.append(k)
        if kws:
            rules.append((kws, tier))
    return rules


def resolve_policy(cx: int, prompt: str | None, bands: list[dict] | None,
                   policy: dict | None) -> tuple[str, str | None, str | None]:
    """Resolve the required tier from the customer's OWN routing policy.

    Two policy modes (see the Routing policy Configure panel):
      - "criteria": free-text rules ("code -> small", "finance -> complex") are
        parsed to keyword→tier. A matching keyword sets the category, but the
        complexity score is a FLOOR: a keyword can route an easy or ambiguous
        query UP to a category, yet never route a genuinely complex query BELOW
        the tier its complexity requires (so "sql -> small" cannot send a hard
        SQL-architecture question to a tiny model).
      - "bands" (default): the complexity score falls into a user-defined band.
    With no user policy at all, the default config thresholds apply.
    Returns (tier, label, matched_keyword)."""
    policy = policy or {}
    mode = policy.get("mode")
    clean = [b for b in (bands or []) if b.get("tier") in _VALID_TIERS]

    # The complexity score's implied tier - the routing FLOOR. Customer bands set
    # it if any were defined; otherwise the default config thresholds do.
    def _score_tier() -> tuple[str, str | None]:
        if clean:
            for b in sorted(clean, key=lambda x: x.get("min", 0)):
                if b.get("min", 0) <= cx <= b.get("max", 100):
                    return b["tier"], b.get("label")
            top = max(clean, key=lambda x: x.get("max", 100))  # above all bands → the top one
            return top["tier"], top.get("label")
        return required_tier(cx), None

    # 1) criteria mode: a keyword sets the category, bounded below by complexity.
    # Prefer structured rules ([{keywords, tier}]) from the row editor; fall back
    # to parsing free text.
    if mode == "criteria" and prompt:
        low = prompt.lower()
        rules = policy.get("rules")
        if rules:
            parsed = []
            for r in rules:
                tier = r.get("tier")
                if tier not in _VALID_TIERS:
                    continue
                kws = [k.strip().lower() for k in re.split(r"[,/]", r.get("keywords") or "") if k.strip()]
                if kws:
                    parsed.append((kws, tier))
        else:
            parsed = parse_criteria(policy.get("text"))
        for kws, tier in parsed:
            for kw in kws:
                if kw and kw in low:
                    floor_tier, _ = _score_tier()
                    # Keyword can raise the tier; complexity wins when the keyword
                    # would under-route a harder query below its required tier.
                    if _RANK[tier] >= _RANK[floor_tier]:
                        return tier, f'criteria "{kw}"', kw
                    return floor_tier, (f'complexity {cx} (kept above criteria "{kw}")'), kw

    # 2) no keyword matched → the complexity score decides (bands or thresholds)
    tier, label = _score_tier()
    return tier, label, None


def _action_label(action: str) -> str:
    """Human phrase for a budget action (a tier cap, or a hard block)."""
    if action == "block":
        return "block new requests"
    return f"cap at {_TIER_LABEL.get(action, action)}"


def _budget_ceiling(consumed_pct: float, downgrade_at: float | None = None,
                    open_only_at: float | None = None,
                    downgrade_action: str | None = None,
                    open_only_action: str | None = None) -> tuple[str, str]:
    """Budget pressure applies a customer-defined ACTION as spend rises. Each of
    the two thresholds carries its own action: cap the ceiling at a chosen tier,
    or 'block' new requests entirely. Returns (action, note) where action is a
    tier id OR the literal 'block'. Defaults preserve the old behaviour (downgrade
    → large-OSS, open-only → small-OSS)."""
    b = routing.load_config()["policy"]["budget"]
    downgrade_at = downgrade_at if downgrade_at is not None else b.get("downgrade_at_pct", 55)
    open_only_at = open_only_at if open_only_at is not None else b.get("open_only_at_pct", 80)
    dg = downgrade_action if downgrade_action in (*_VALID_TIERS, "block") else "large-oss"
    oo = open_only_action if open_only_action in (*_VALID_TIERS, "block") else "small-oss"
    # Apply the action for the HIGHEST threshold spend has crossed, regardless of
    # which field holds the larger number - so an inverted config (e.g. downgrade
    # set above open-only) still behaves sensibly and matches the % shown.
    crossed = [(t, a) for (t, a) in ((downgrade_at, dg), (open_only_at, oo)) if consumed_pct >= t]
    if crossed:
        thresh, action = max(crossed, key=lambda x: x[0])
        return action, f"Budget {consumed_pct:.0f}% consumed (≥{thresh:.0f}%) - {_action_label(action)}."
    return "frontier", ""


def classify_complexity(prompt: str, model_id: str, with_cost: bool = False):
    """Live routing: ask the ROUTING LLM to score the prompt's complexity 0-100 and
    route on that. Small models answer this in one cheap call; on any failure fall
    back to the heuristic classifier so routing never blocks."""
    rubric = (
        "You are a routing classifier. Rate how COMPLEX this question is on a 0-100 "
        "integer scale: 0-34 = trivial lookup / short task, 35-74 = multi-step reasoning "
        "or analysis, 75-100 = open-ended expert reasoning / architecture / strategy. "
        "Judge difficulty, not length. Respond with ONLY the integer.\n\n"
        f"Question:\n{prompt}"
    )
    classifier_cost = 0.0
    try:
        r = models.live_query(models.by_id(model_id), rubric, max_tokens=8, temperature=0.0,
                              tags={"routing": "classifier"})
        classifier_cost = r["cost_usd"]
        m = re.search(r"\d{1,3}", r.get("answer") or "")
        if m:
            score = max(0, min(100, int(m.group())))
            return (score, r["cost_usd"]) if with_cost else score
    except Exception:  # noqa: BLE001 - fall back to the heuristic classifier
        pass
    score = routing.classify(prompt or "")
    return (score, classifier_cost) if with_cost else score


def run(selected_ids: list[str], features: list[str], complexity: int | None = None,
        prompt: str | None = None, budget: dict | None = None,
        bands: list[dict] | None = None, policy: dict | None = None,
        router_model: str | None = None, fallback: dict | None = None,
        guardrails: dict | None = None, rate_limit: dict | None = None,
        access: dict | None = None,
        user: str | None = None, demo: bool = True) -> dict:
    """Route the question over the customer's selected models.

    The customer's OWN routing policy (see resolve_policy) is either user-defined
    complexity `bands` OR free-text criteria in `policy` ({"mode": "criteria",
    "text": ...}). When absent the default config thresholds apply.

    When `budget` is applied ({"applied": True, "consumedPct": float, "capUsd": ...,
    "downgradeAction", "openOnlyAction"}) the customer's per-threshold action fires
    as spend rises - cap the ceiling at a chosen tier, or block new requests. Model
    selection is otherwise unchanged: still the cheapest selected model that clears
    the (eased) bar."""
    sel: list[models.Model] = []
    for mid in selected_ids:
        try:
            sel.append(models.by_id(mid))
        except KeyError:
            pass
    if not sel:
        return {"error": "Pick at least one model for the gateway."}
    # Only route to model services this workspace actually exposes (no-op in demo mode;
    # a failed discovery keeps the picks, a successful one that matches none is an error).
    try:
        sel, candidate_source = models.availability(sel)
    except models.NoAvailableModelService as e:
        return {"error": str(e), "code": "no_available_model_service"}

    # ---- App-layer governance (Idea 2): the gateway app enforces these ITSELF, on
    # every request, before any model call - real for any endpoint, no endpoint config.
    mask_note: str | None = None
    # 1) Rate limit (per user, per minute). Authoritative limit = the model service's
    # config.rate_limits (Unity Gateway returns 429). The in-process window here is the
    # labelled app-side fallback: demo simulation, or live only with FINOPS_APP_RATE_LIMIT.
    if (rate_limit and rate_limit.get("enabled") and "rate-limits" in features
            and app_rate_limit_enabled(demo)):
        per_min = max(1, int(rate_limit.get("perMin") or 60))
        who = user or "you"
        allowed, count = _rate_check(who, per_min)
        if not allowed:
            return {"blocked": True,
                    "reason": (f"Rate limit reached: {per_min} requests/minute for '{who}'. Refused before "
                               f"any model was called by the app-side pre-check (fallback; in production "
                               f"the model service's Unity Gateway rate limit is authoritative)."),
                    "trace": [{"kind": "feature", "text": "Rate limits: app-side pre-check (fallback - Unity Gateway model-service limits are the source of truth)"},
                              {"kind": "route", "text": f"{count} requests in the last minute ≥ limit {per_min} → refused"}]}
    # 2) Guardrails (PII + keyword) - block the request, or mask the matches and proceed.
    if guardrails and guardrails.get("enabled") and "guardrails" in features:
        pii = guardrails.get("pii", True)
        kws = guardrails.get("keywords") or []
        findings = _guard.scan(prompt or "", pii=pii, keywords=kws)
        if findings:
            cats = ", ".join(sorted({f["category"] for f in findings}))
            if guardrails.get("mode", "block") == "block":
                return {"blocked": True,
                        "reason": (f"Blocked by AI guardrails: detected {cats}. The gateway refused the "
                                   f"request before any model was called (app-enforced guardrail)."),
                        "trace": [{"kind": "feature", "text": "AI guardrails applied at the gateway (app-enforced)"},
                                  {"kind": "route", "text": f"Detected {len(findings)} sensitive item(s): {cats} → blocked"}]}
            masked, _ = _guard.mask(prompt or "", pii=pii, keywords=kws)
            prompt = masked  # the sanitized prompt is what gets classified + sent
            mask_note = f"AI guardrails masked {len(findings)} item(s) ({cats}) before routing"
    # 3) Access control (ABAC): restrict this requester's GROUP to allowed tiers,
    # before routing. Mirrors a UC ABAC policy (EXECUTE on model endpoints by group,
    # e.g. "frontier/Anthropic models -> data scientists only"); the app enforces the
    # same per the signed-in user's group. A denied tier is filtered out of the
    # candidate set so routing picks within allowed tiers; if nothing is allowed, block.
    access_note: str | None = None
    if access and access.get("enabled") and "access-control" in features:
        allowed = {t for t in (access.get("allowedTiers") or []) if t in _VALID_TIERS}
        group = access.get("group") or "this group"
        if allowed:
            tiers_txt = ", ".join(_TIER_LABEL[t] for t in sorted(allowed, key=lambda t: _RANK[t]))
            permitted = [m for m in sel if m.tier in allowed]
            if not permitted:
                return {"blocked": True,
                        "reason": (f"Access policy: {group} may only use {tiers_txt}, but none of the "
                                   f"selected models are in an allowed tier. No model was called."),
                        "trace": [{"kind": "feature", "text": "Access control applied at the gateway (ABAC)"},
                                  {"kind": "route", "text": f"{group} restricted to {tiers_txt} → no permitted model → blocked"}]}
            denied = [m for m in sel if m.tier not in allowed]
            sel = permitted
            if denied:
                access_note = f"Access policy: {group} restricted to {tiers_txt} ({len(denied)} model(s) denied)"

    # Complexity: a manual/curated pin wins; else the routing LLM classifies it
    # (live mode), else the heuristic classifier (demo/offline).
    if complexity is not None:
        cx = complexity
    elif not demo and router_model:
        cx = classify_complexity(prompt or "", router_model)
    else:
        cx = routing.classify(prompt or "")
    # Token counts scale with the prompt (input) and complexity (output) - same
    # basis as the Compare tab, so per-query costs line up across the two tabs
    # (instead of a fixed illustrative request size).
    in_tok, out_tok = models.demo_token_counts(prompt, cx)

    def _cheapest(ms: list[models.Model]) -> models.Model:
        return min(ms, key=lambda m: m.cost_usd(in_tok, out_tok))

    # The add-on cost of the small LLM that classifies (routes) the prompt - shown
    # so the story is "even after paying the router, routing cheaper still wins".
    routing_overhead, router_short = models.router_overhead_usd(prompt, model_id=router_model)

    base_req, band_label, matched_kw = resolve_policy(cx, prompt, bands, policy)
    base_rank = _RANK[base_req]

    # How the policy landed on the required tier - reused in the reason + trace.
    if matched_kw:
        policy_desc = f"Criteria matched '{matched_kw}' → {_TIER_LABEL[base_req]}"
    elif band_label:
        policy_desc = f"Complexity {cx} in the {band_label} band → {_TIER_LABEL[base_req]}"
    else:
        policy_desc = f"Complexity {cx} → {_TIER_LABEL[base_req]}"

    budget_applied = bool(budget and budget.get("applied"))
    consumed_pct = float(budget.get("consumedPct", 0.0)) if budget_applied else 0.0
    dg_pct = budget.get("downgradeAtPct") if budget_applied else None
    oo_pct = budget.get("openOnlyAtPct") if budget_applied else None
    dg_action = budget.get("downgradeAction") if budget_applied else None
    oo_action = budget.get("openOnlyAction") if budget_applied else None
    frontier_bar = min(95, round(55 + 40 * (consumed_pct / 100))) if budget_applied else None
    action, budget_note = _budget_ceiling(consumed_pct, dg_pct, oo_pct, dg_action, oo_action) if budget_applied else ("frontier", "")

    # A 'block' action refuses the request entirely - no model is called.
    if budget_applied and action == "block":
        feat_labels = {f["id"]: f["label"] for f in FEATURES}
        trace = [{"kind": "feature", "text": f"{feat_labels[fid]}: {ENFORCED_BY.get(fid, 'applied')}"}
                 for fid in features if fid in feat_labels]
        band_txt = f" ({band_label} band)" if band_label and not matched_kw else ""
        trace.append({"kind": "route", "text": f"Classified complexity {cx}{band_txt} → needs {_TIER_LABEL[base_req]}"})
        trace.append({"kind": "route", "text": budget_note})
        trace.append({"kind": "serve", "text": "Request refused - no model called, no spend incurred."})
        return {
            "blocked": True,
            "complexity": cx,
            "bandLabel": band_label,
            "matchedRule": matched_kw,
            "requiredTier": base_req,
            "reason": (f"{policy_desc}, but {budget_note.rstrip('.').lower()}. New gateway "
                       f"requests are refused by your budget policy until spend resets."),
            "appliedFeatures": [f for f in features if f in feat_labels],
            "budget": {
                "applied": True, "consumedPct": consumed_pct,
                "capUsd": (budget or {}).get("capUsd"),
                "frontierBarPct": frontier_bar, "downgraded": True,
                "blocked": True, "note": budget_note,
            },
            "trace": trace,
        }

    ceiling = action if action in _VALID_TIERS else "frontier"
    ceiling_rank = _RANK[ceiling]

    # Route to the CHEAPEST selected model that clears the complexity bar, but
    # never above the budget ceiling. Budget only ever routes CHEAPER - with no
    # budget the ceiling is 'frontier', so this is exactly cheapest-sufficient
    # (consistent with the app's thesis; enabling a budget never costs more).
    target_rank = min(base_rank, ceiling_rank)
    in_band = [m for m in sel if target_rank <= _RANK[m.tier] <= ceiling_rank]
    under_cap = [m for m in sel if _RANK[m.tier] <= ceiling_rank]

    if in_band:
        chosen = _cheapest(in_band)
    elif under_cap:
        # Can't clear the quality bar within budget → best (most capable) affordable.
        top = max(_RANK[m.tier] for m in under_cap)
        chosen = _cheapest([m for m in under_cap if _RANK[m.tier] == top])
    else:
        chosen = _cheapest(sel)  # every pick is pricier than the cap

    budget_changed = budget_applied and _RANK[chosen.tier] < base_rank
    if budget_applied and not under_cap:
        budget_note += " · none of your picks are at/under the cap"
        reason = (
            f"{policy_desc}, but the budget is {consumed_pct:.0f}% consumed and every model you selected is "
            f"pricier than the {_TIER_LABEL[ceiling]} cap - routed to the cheapest you picked ({chosen.short}). "
            f"Add a large- or small-OSS model to route cheaper."
        )
    elif budget_changed:
        reason = (
            f"{policy_desc}, but the budget is {consumed_pct:.0f}% consumed - capped at {_TIER_LABEL[ceiling]} "
            f"and routed to {chosen.short}, the cheapest that fits."
        )
    elif _RANK[chosen.tier] >= base_rank:
        reason = (
            f"{policy_desc} - routed to {chosen.short}, the cheapest of your models that clears the bar."
        )
        if budget_applied and action == "frontier":
            reason += (
                f" Budget is {consumed_pct:.0f}% consumed, below your cap thresholds, so budget didn't "
                f"tighten routing (raise Consumed % or lower a threshold to see the cap engage)."
            )
    else:
        reason = (
            f"{policy_desc}, but none of your picks reaches it - routed to {chosen.short}, "
            f"the most capable you selected."
        )
    req = chosen.tier

    # V2 true router: compress the prompt (and select/trim the tool schemas) BEFORE
    # the model call, so the request that actually leaves is smaller. Both are
    # measured so the saving is provable; the compressed prompt is what we send.
    prompt_comp = compress.compress_prompt(prompt or "") if "compression" in features else {
        "compressed": prompt or "", "tokensBefore": 0, "tokensAfter": 0, "savedTokens": 0, "savedPct": 0}
    from . import tools as tools_mod
    tool_catalog, tool_source = tools_mod.catalog()  # REAL UC functions when configured, else sample
    tool_comp = compress.compress_tools(prompt or "", tool_catalog)
    tool_comp["source"] = tool_source
    send_prompt = prompt_comp["compressed"] or (prompt or "")

    # Fallbacks: the authoritative failover is the model service's
    # config.routing.fallback.destinations (Unity Gateway retries itself). The ordered chain
    # below is the labelled APP-SIDE FALLBACK: demo simulation, or live only with
    # FINOPS_APP_FALLBACK=true. `sel`-scoped.
    sel_by_id = {m.id: m for m in sel}
    fb_requested = "fallbacks" in features and bool(fallback and fallback.get("enabled", True))
    fb_on = fb_requested and app_fallback_enabled(demo)
    fb_ids = [i for i in (fallback or {}).get("order", []) if i in sel_by_id] if fb_on else []
    if fb_on and not fb_ids:  # default order: the selected models as given
        fb_ids = [m.id for m in sel]
    # Serve order: the routed model first, then the fallback chain (deduped).
    serve_chain = [chosen] + [sel_by_id[i] for i in fb_ids if i != chosen.id]
    fb_armed = [m.short for m in serve_chain] if fb_on and len(serve_chain) > 1 else []
    fb_fired = False
    fb_from: str | None = None
    served = chosen

    # Produce the actual answer + a quality score for the Result panel. Live mode
    # calls the chosen model (real answer/tokens/latency + a real LLM-as-judge);
    # demo mode synthesises so it runs offline. Token counts feed the cost below.
    if demo:
        answer = compare._demo_answer(prompt or "")
        judge_score = models.demo_judge(chosen)
        judge_reason = compare._demo_judge_reason(judge_score)
        latency = models.demo_latency_ms(chosen)
    else:
        chain = serve_chain if fb_on else [chosen]
        last_err = None
        served_ok = False
        for idx, cand in enumerate(chain):
            try:
                live = models.live_query(cand, send_prompt,
                                         max_tokens=compare._ANSWER_MAX_TOKENS, system=compare._ANSWER_SYSTEM,
                                         temperature=0.0,
                                         tags={"routing": "app-fallback" if idx else "gateway-run",
                                               "required_tier": base_req, "complexity": cx})
                answer = live["answer"] or "(no answer returned)"
                in_tok, out_tok, latency = live["input_tokens"], live["output_tokens"], live["latency_ms"]
                from .appconfig import load_config
                try:
                    if load_config()["judgeEnabled"]:
                        judge_score, judge_reason = judge.score_and_reason(prompt or "", answer)
                    else:
                        judge_score, judge_reason = None, "Judge disabled"
                except Exception:  # noqa: BLE001 - optional judging must not retry inference
                    judge_score, judge_reason = None, "Judge unavailable"
                served = cand
                if idx > 0:  # the routed model failed; a fallback served
                    fb_fired = True
                    fb_from = chosen.short
                served_ok = True
                break
            except Exception as e:  # noqa: BLE001 - try the next model in the chain
                last_err = e
                continue
        if not served_ok:
            answer = f"[error calling {chosen.short}: {str(last_err)[:160]}]"
            judge_score, judge_reason, latency = 0.0, "", 0

    # Cost/quality/logging reflect the model that ACTUALLY answered (`served`), while
    # `chosen` stays the routed model so the routing trace reads true.
    baseline = max(sel, key=lambda m: m.cost_usd(in_tok, out_tok))
    cost = served.cost_usd(in_tok, out_tok)
    base_cost = baseline.cost_usd(in_tok, out_tok)
    savings = base_cost - cost
    savings_pct = round(savings / base_cost * 100, 1) if base_cost > 0 else 0.0

    # A short, honest trace: governance ticks first, then classify → route → serve.
    feat_labels = {f["id"]: f["label"] for f in FEATURES}
    trace: list[dict] = []
    for fid in features:
        if fid in feat_labels:
            trace.append({"kind": "feature", "text": f"{feat_labels[fid]}: {ENFORCED_BY.get(fid, 'applied')}"})
    if mask_note:
        trace.append({"kind": "feature", "text": mask_note})
    if access_note:
        trace.append({"kind": "feature", "text": access_note})
    if matched_kw:
        trace.append({"kind": "route", "text": f"Router ({router_short}) matched criteria '{matched_kw}' → needs {_TIER_LABEL[base_req]}"})
    else:
        band_txt = f" ({band_label} band)" if band_label else ""
        trace.append({"kind": "route", "text": f"Router ({router_short}) scored complexity {cx}{band_txt} → needs {_TIER_LABEL[base_req]}"})
    if budget_applied and budget_note:
        trace.append({"kind": "route", "text": budget_note})
    elif budget_applied:
        trace.append({"kind": "route", "text": f"Budget {consumed_pct:.0f}% consumed - below your cap thresholds, no downgrade (all tiers available)"})
    trace.append({"kind": "route", "text": f"Routed to {chosen.short} ({_TIER_LABEL[chosen.tier]})"})
    if fb_armed:
        trace.append({"kind": "feature", "text": f"App-side fallback armed (non-authoritative): {' → '.join(fb_armed)}"})
    elif fb_requested:
        trace.append({"kind": "feature", "text": "Fallbacks delegated to Unity Gateway (model-service fallback destinations)"})
    if fb_fired:
        trace.append({"kind": "route", "text": f"App-side fallback fired: {fb_from} failed → served by {served.short}"})
    trace.append({"kind": "serve", "text": f"Served by {served.short} via Unity Gateway model service {served.id} · {latency} ms"})

    # The auditable Smart Routing decision (task-type family, language family,
    # complexity label, plain-English rationale) - describes the ROUTED target.
    decision = smartrouting.decision(
        prompt or "", cx, base_req, _TIER_LABEL[base_req],
        chosen.short, chosen.tier, router_short, matched_kw)

    return {
        "chosen": {"id": served.id, "short": served.short, "tier": served.tier},
        "routedTo": {"id": chosen.id, "short": chosen.short, "tier": chosen.tier},
        "decision": decision,
        "fallback": {
            "enabled": fb_requested,
            "enforcedBy": "app (fallback)" if fb_on else "unity-gateway",
            "armed": fb_armed,          # ordered shorts the app-side chain would try
            "fired": fb_fired,          # an app-side fallback actually served this request
            "from": fb_from,            # the routed model that failed (when fired)
        } if fb_requested else None,
        "costUsd": cost,
        "latencyMs": latency,
        "judgeScore": judge_score,
        "judgeReason": judge_reason,
        "answer": answer,
        "inputTokens": in_tok,
        "outputTokens": out_tok,
        "complexity": cx,
        "bandLabel": band_label,
        "matchedRule": matched_kw,
        "requiredTier": req,
        "baseRequiredTier": base_req,
        "reason": reason,
        "baseline": {"short": baseline.short, "costUsd": base_cost},
        "savingsUsd": savings,
        "savingsPct": savings_pct,
        # The small-LLM router add-on, and the all-in cost (routed + router). Even
        # after paying the router, the all-in stays far under the frontier baseline.
        "routingOverheadUsd": routing_overhead,
        "routerModel": router_short,
        "allInCostUsd": cost + routing_overhead,
        "cheaperThanBaselineX": round(base_cost / (cost + routing_overhead), 1) if (cost + routing_overhead) > 0 else None,
        "compression": {"prompt": prompt_comp, "tools": tool_comp},
        "appliedFeatures": [f for f in features if f in feat_labels],
        "candidateSource": candidate_source,
        "budget": {
            "applied": budget_applied,
            "consumedPct": consumed_pct,
            "capUsd": (budget or {}).get("capUsd"),
            "frontierBarPct": frontier_bar,
            "downgraded": budget_changed,
            "note": budget_note,
        } if budget_applied else None,
        "trace": trace,
    }
