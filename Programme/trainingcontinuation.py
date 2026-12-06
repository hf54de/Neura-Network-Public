"""Rollback boundaries for extensions of a single training-history run."""
from copy import deepcopy
import math


CHECKPOINTS = "continuation_checkpoints"
EDITOR_STATE = "rollback_editor_state"


def run_checkpoint(entry):
    """Keep the persisted state without recursively copying older boundaries."""
    return deepcopy({key: value for key, value in entry.items()
                     if key not in (CHECKPOINTS, EDITOR_STATE)})


def checkpoints_after_extension(entry, completed_epochs, base_epochs, *,
                                editor_state=None, network_state=None):
    """Record one boundary only after the same run gained completed epochs."""
    checkpoints = deepcopy(entry.get(CHECKPOINTS, []))
    if (base_epochs == entry["completed_epochs"]
            and completed_epochs > base_epochs
            and isinstance(entry.get("network_state"), dict)):
        checkpoint = run_checkpoint(entry)
        if editor_state is not None:
            checkpoint[EDITOR_STATE] = deepcopy(editor_state)
        if network_state is not None:
            checkpoint["network_state"] = deepcopy(network_state)
        checkpoints.append(checkpoint)
    return checkpoints


def validate_checkpoints(entry, validate_run):
    """Validate flat, chronological snapshots with the existing run validator."""
    checkpoints = entry.get(CHECKPOINTS, [])
    if not isinstance(checkpoints, list):
        raise ValueError("Invalid continuation checkpoints")
    previous_epoch = 0
    for checkpoint in checkpoints:
        if not isinstance(checkpoint, dict) or CHECKPOINTS in checkpoint:
            raise ValueError("Invalid continuation checkpoint")
        validate_run(checkpoint)
        editor_state = checkpoint.get(EDITOR_STATE)
        if editor_state is not None:
            ids = {n["id"] for n in checkpoint["network_state"]["neurons"]}
            if not isinstance(editor_state, dict) or set(editor_state) != {"before", "after"}:
                raise ValueError("Invalid continuation editor state")
            for state in editor_state.values():
                if (not isinstance(state, dict) or not isinstance(state.get("settings"), dict)
                        or not isinstance(state.get("neurons"), list)):
                    raise ValueError("Invalid continuation editor state")
                seen = set()
                for neuron in state["neurons"]:
                    if (not isinstance(neuron, dict) or not isinstance(neuron.get("id"), int)
                            or neuron["id"] not in ids or neuron["id"] in seen
                            or any(not isinstance(neuron.get(key), (int, float))
                                   or isinstance(neuron[key], bool) or not math.isfinite(neuron[key])
                                   for key in ("input_value", "target_value"))):
                        raise ValueError("Invalid continuation neuron state")
                    seen.add(neuron["id"])
                if seen != ids:
                    raise ValueError("Incomplete continuation neuron state")
        epoch = checkpoint["completed_epochs"]
        if (checkpoint["run_id"] != entry["run_id"]
                or not previous_epoch < epoch < entry["completed_epochs"]
                or not isinstance(checkpoint.get("network_state"), dict)
                or any(checkpoint.get(key) != entry.get(key) for key in (
                    "training_context", "parent_run_id", "solver", "learning_rate",
                    "momentum", "shuffle_seed", "initial_network_state"))
                or checkpoint["elapsed_seconds"] > entry["elapsed_seconds"]):
            raise ValueError("Inconsistent continuation checkpoint")
        for key in ("curve_points", "maximum_error_curve_points"):
            if any(point[0] > epoch for point in checkpoint.get(key, [])):
                raise ValueError("Continuation checkpoint contains later epochs")
        previous_epoch = epoch


def previous_training_run(entry):
    """Pop a boundary in a detached copy; the discarded extension has no redo."""
    checkpoints = entry.get(CHECKPOINTS, [])
    if not checkpoints:
        return None
    restored = deepcopy(checkpoints[-1])
    restored[CHECKPOINTS] = deepcopy(checkpoints[:-1])
    return restored
