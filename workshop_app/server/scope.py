"""Select the same core and tactical activities for the app and its exports."""
from . import store
from .config import get_accelerators, get_steps

SCOPE_KEY = "__workshop_scope__"


def touched(record: dict) -> bool:
    return bool(record.get("outcome") or record.get("poc") or record.get("notes")
                or record.get("status", "not_started") != "not_started")


def current(progress: dict | None = None) -> dict:
    progress = store.get() if progress is None else progress
    saved = progress.get(SCOPE_KEY, {}).get("last_result")
    if isinstance(saved, dict):
        return {"accelerator_ids": saved.get("accelerator_ids", []),
                "extension_ids": saved.get("extension_ids", [])}
    groups = get_accelerators().get("accelerators", [])
    return {
        "accelerator_ids": [g["id"] for g in groups
                            if any(touched(progress.get(s["id"], {})) for s in g["steps"])],
        "extension_ids": [],
    }


def steps_for(group: dict, progress: dict, selection: dict) -> list[dict]:
    quick = group.get("quickstart_step_ids")
    extensions = set(selection.get("extension_ids", []))
    return [s for s in group["steps"]
            if (s["id"] in quick if quick is not None else s.get("stage") != "extension")
            or s["id"] in extensions or touched(progress.get(s["id"], {}))]


def validate(selection: dict) -> None:
    groups = get_accelerators().get("accelerators", [])
    ids = {g["id"] for g in groups}
    step_ids = {s["id"] for g in groups + get_steps().get("pillars", []) for s in g["steps"]}
    if set(selection["accelerator_ids"]) - ids or set(selection["extension_ids"]) - step_ids:
        raise ValueError("Scope contains an unknown accelerator or activity.")
