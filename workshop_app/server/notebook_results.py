"""Restore notebook evidence before running checks or writing another export."""
import json
from pathlib import Path


def restore_results(directory: str, activities: dict, *, service: str) -> dict:
    """Validate the whole export before returning any restored activity records."""
    if not directory.startswith("/Volumes/"):
        raise ValueError("Choose the existing /Volumes/... directory containing your notebook export.")
    document = json.loads((Path(directory) / "workshop_outcomes.json").read_text())
    if document.get("execution_route") != "notebook" or document.get("schema_version") != 3:
        raise ValueError("Choose an outcomes export from this notebook route (schema version 3).")
    prior_service = document.get("service")
    if prior_service and prior_service != service:
        raise ValueError(f"This export belongs to {prior_service}; configure that service before restoring.")
    restored = {}
    for group in document.get("pillars", []):
        for row in group.get("steps", []):
            step_id = row.get("step_id")
            if step_id not in activities:
                continue
            outcome = "poc" if row.get("poc") else row.get("outcome")
            if outcome not in (None, "done", "na", "poc"):
                raise ValueError(f"Invalid recorded outcome for {step_id}.")
            if not isinstance(row.get("checks", {}), dict) or not isinstance(row.get("notes", "") or "", str):
                raise ValueError(f"Invalid evidence record for {step_id}.")
            restored[step_id] = {"outcome": outcome, "notes": row.get("notes") or "",
                                 "checks": row.get("checks", {})}
    return restored
