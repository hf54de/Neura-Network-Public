"""Visible training numbers, independent of permanent run identities."""
import re
from datetime import datetime, timezone


def run_number(run):
    return run.get("display_number", run.get("run_id", "–"))


def number_for_id(history, run_id):
    return next((run_number(run) for run in history if run.get("run_id") == run_id), run_id)


def next_number(history, run_id, enabled=False):
    return max((run_number(run) for run in history), default=0) + 1 if enabled else run_id


def chronological_runs(history):
    def key(run):
        try:
            stamp = datetime.fromisoformat(run.get("timestamp", ""))
            return stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)
        except (TypeError, ValueError):
            return datetime.max.replace(tzinfo=timezone.utc)
    return sorted(history, key=key)


def renumber_runs(history):
    """Only update visible numbers, including saved continuation boundaries."""
    def apply(run, number):
        run["display_number"] = number
        for checkpoint in run.get("continuation_checkpoints", []):
            apply(checkpoint, number)
    for number, run in enumerate(chronological_runs(history), 1):
        apply(run, number)


def protocol_run_text(text, history, translate):
    """Render legacy journal references without rewriting stored parameters."""
    numbers = {run["run_id"]: run_number(run) for run in history}
    parent = re.fullmatch(r"(?:Fortsetzung von Lauf|Continuation of run)\s+(\d+)", str(text), re.IGNORECASE)
    if parent:
        run_id = int(parent.group(1))
        return (translate("protocol.parent_run_suffix", run=numbers[run_id]) if run_id in numbers
                else translate("protocol.parent_deleted"))
    def reference(match):
        run_id = int(match.group(2))
        if run_id not in numbers:
            return translate("history.deleted_run")
        return match.group(1) + str(numbers[run_id])
    # Old journals contain either language. Match run references, never bare
    # numbers (epochs, rates, results and timestamps must remain untouched).
    return re.sub(r"\b((?:Trainingslauf|Training run|Lauf|Run)\s+)(\d+)\b",
                  reference, str(text), flags=re.IGNORECASE)
