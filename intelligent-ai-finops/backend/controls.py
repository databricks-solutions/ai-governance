"""App-layer controls complement Unity Gateway service policies."""
import copy
import hashlib
import json

from . import guardrails

_ACTION_RANK = {"none": 0, "frontier": 0, "large-oss": 1, "small-oss": 2, "block": 3}


def _stricter(key, old, new):
    if key == "models":
        return bool(new) and set(new) <= set(old)
    if not isinstance(old, dict) or not isinstance(new, dict):
        return False
    if key not in {"guardrails", "budget", "rateLimit", "fallback"}:
        return False
    merged = {**old, **new}
    # An inactive saved control imposes no constraints beyond preserving inactivity
    # for fallback, where disabling removes a possible route.
    if key == "fallback":
        if not merged.get("enabled", True):
            return True
        old_order = old.get("order") or []
        new_order = merged.get("order") or []
        return (old.get("enabled", True) and
                (not old_order or bool(new_order) and set(new_order) <= set(old_order)))
    if not old.get("enabled"):
        return True
    if not merged.get("enabled"):
        return False
    for field, value in new.items():
        if field == "enabled" or value == old.get(field):
            continue
        if key == "guardrails":
            if field in {"pii", "outputEnabled"} and (value or not old.get(field, True)):
                continue
            if field == "keywords" and set(value) >= set(old.get(field) or []):
                continue
            if field == "mode" and value == "block":
                continue
        if key == "rateLimit" and field == "perMin" and 0 < value <= old.get(field, 60):
            continue
        if key == "budget":
            if field in {"capUsd", "downgradeAtPct", "openOnlyAtPct"}:
                from . import routing
                configured = routing.load_config()["policy"]["budget"]
                defaults = {"capUsd": float("inf"), "downgradeAtPct": configured.get("downgrade_at_pct", 55),
                            "openOnlyAtPct": configured.get("open_only_at_pct", 80)}
                if value is not None and 0 < value <= (old.get(field) or defaults[field]):
                    continue
            if field in {"downgradeAction", "openOnlyAction"}:
                default = "large-oss" if field == "downgradeAction" else "small-oss"
                if value in _ACTION_RANK and _ACTION_RANK[value] >= _ACTION_RANK.get(old.get(field, default), 3):
                    continue
            if field == "unavailableAction" and value == "fail-closed":
                continue
        return False
    if key == "budget":
        from . import gateway, routing
        defaults = routing.load_config()["policy"]["budget"]
        points = {0, 100}
        for config in (old, merged):
            points.update((config.get("downgradeAtPct", defaults.get("downgrade_at_pct", 55)),
                           config.get("openOnlyAtPct", defaults.get("open_only_at_pct", 80))))
        def rank(config, point):
            action, _ = gateway._budget_ceiling(point, config.get("downgradeAtPct"), config.get("openOnlyAtPct"),
                                               config.get("downgradeAction"), config.get("openOnlyAction"))
            return _ACTION_RANK[action]
        if any(rank(merged, p + delta) < rank(old, p + delta) for p in points for delta in (-0.001, 0, 0.001)):
            return False
    return True


def policy(saved, options):
    """Merge partial request controls only when they preserve or tighten policy."""
    result = copy.deepcopy(saved)
    for key, value in (options or {}).items():
        old = saved.get(key)
        if old is not None and value != old and not _stricter(key, old, value):
            raise ValueError(f"Request cannot loosen saved mandatory policy: {key}")
        result[key] = {**old, **value} if isinstance(old, dict) and isinstance(value, dict) else copy.deepcopy(value)
    return result


def scan_messages(messages, config):
    """Scan message text and tool arguments, retaining non-text content/metadata."""
    result = copy.deepcopy(messages)
    findings = []
    if not config.get("enabled"):
        return result, findings

    def scan_field(obj, field):
        text = obj.get(field)
        if not isinstance(text, str):
            return
        found = guardrails.scan(text, pii=config.get("pii", True), keywords=config.get("keywords") or [])
        findings.extend(found)
        if found and config.get("mode", "block") == "mask":
            obj[field], _ = guardrails.mask(text, pii=config.get("pii", True), keywords=config.get("keywords") or [])

    for message in result:
        content = message.get("content")
        if isinstance(content, str):
            scan_field(message, "content")
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    # OpenAI text, input_text, output_text and future text-like parts.
                    scan_field(part, "text")
        for call in message.get("tool_calls") or []:
            function = call.get("function") if isinstance(call, dict) else None
            if isinstance(function, dict):
                scan_field(function, "arguments")
        if isinstance(message.get("function_call"), dict):
            scan_field(message["function_call"], "arguments")
    return result, findings


def guardrail_receipt(findings, action):
    return {"guardrail": {"action": action, "categories": sorted({f["category"] for f in findings}),
                          "count": len(findings), "layer": "app"}}


def cache_scope(user, messages, params, policy):
    payload = {"user": user, "context": messages[:-1], "params": params, "policy": policy, "version": 3}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
