"""App-layer controls complement Unity Gateway service policies."""
import copy
import hashlib
import json

from . import guardrails


def policy(saved, options):
    """Saved controls are mandatory. Reject replacement; allow candidate subsets."""
    result = copy.deepcopy(saved)
    for key, value in (options or {}).items():
        if key in saved and saved[key] is not None and value != saved[key]:
            if key == "models" and value and set(value) <= set(saved[key]):
                result[key] = value
                continue
            raise ValueError(f"Request cannot replace saved mandatory policy: {key}")
        result[key] = value
    return result


def scan_messages(messages, config):
    """Scan every text part, retaining non-text content and message metadata."""
    result = copy.deepcopy(messages)
    findings = []
    if not config.get("enabled"):
        return result, findings
    for message in result:
        content = message.get("content")
        parts = [{"type": "text", "text": content}] if isinstance(content, str) else content
        for part in parts or []:
            if not isinstance(part, dict) or part.get("type") != "text":
                continue
            text = part.get("text", "")
            found = guardrails.scan(text, pii=config.get("pii", True), keywords=config.get("keywords") or [])
            findings.extend(found)
            if found and config.get("mode", "block") == "mask":
                part["text"], _ = guardrails.mask(text, pii=config.get("pii", True), keywords=config.get("keywords") or [])
        if isinstance(content, str):
            message["content"] = parts[0]["text"]
    return result, findings


def cache_scope(user, messages, params, policy):
    payload = {"user": user, "context": messages[:-1], "params": params, "policy": policy, "version": 2}
    return "v2-" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
