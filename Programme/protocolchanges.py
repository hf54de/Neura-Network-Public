"""Localized target-change summaries, including conservative legacy rendering."""
import math
import re
from numberformat import format_number


TARGET_FIELDS = ("training_target_mode", "training_section_epochs", "maximum_epochs", "error_limit")
FIELD_LABELS = {
    "Training target": ("training_target_mode", "en"),
    "Trainingsziel": ("training_target_mode", "de"),
    "Epochs per section": ("training_section_epochs", "en"),
    "Epochen pro Abschnitt": ("training_section_epochs", "de"),
    "Maximum epochs": ("maximum_epochs", "en"),
    "Maximale Epochen": ("maximum_epochs", "de"),
    "Error limit": ("error_limit", "en"),
    "Fehlergrenze": ("error_limit", "de"),
}
FIELD_LABELS = {label.casefold(): value for label, value in FIELD_LABELS.items()}


def valid_target_change(change):
    if not isinstance(change, dict) or set(change) != {"before", "after"}:
        return False
    for state in change.values():
        if not isinstance(state, dict) or set(state) != set(TARGET_FIELDS):
            return False
        if state["training_target_mode"] not in (None, "one", "epochs", "limit"):
            return False
        for key in TARGET_FIELDS[1:]:
            value = state[key]
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return False
            try:
                if not math.isfinite(value) or value <= 0:
                    return False
            except OverflowError:
                return False
            if key != "error_limit" and not isinstance(value, int):
                return False
    return True


def target_value(field, value, state, language):
    if value is None:
        return "—"
    if field == "training_target_mode":
        if value == "epochs":
            epochs = target_value("training_section_epochs", state.get("training_section_epochs"), state, language)
            return language.text("protocol.change.target_epochs", epochs=epochs)
        return language.text("protocol.change.target_" + value)
    if field in ("training_section_epochs", "maximum_epochs"):
        text = f"{value:,}"
        return text.replace(",", ".") if language.current_language == "de" else text
    text = format_number(value, significant_digits=12, scientific_lower=1e-8, scientific_upper=1e20)
    return text.replace(".", ",") if language.current_language == "de" else text


def target_change_rows(change, language):
    """Return field IDs and rendered rows, or None for an invalid optional payload."""
    if not valid_target_change(change):
        return None
    before, after = change["before"], change["after"]
    return [(key, language.text("protocol.param." + key),
             target_value(key, before[key], before, language) + " → "
             + target_value(key, after[key], after, language))
            for key in TARGET_FIELDS if before[key] != after[key]]


def _legacy_integer(text, source_language):
    text = text.strip().replace("\u00a0", "").replace("\u202f", "")
    separator = "." if source_language == "de" else ","
    if re.fullmatch(r"\d+", text):
        return int(text)
    if re.fullmatch(r"\d{1,3}(?:" + re.escape(separator) + r"\d{3})+", text):
        return int(text.replace(separator, ""))
    return None


def _legacy_value(field, text, source_language, language):
    text = str(text).strip()
    if text in ("—", "None", ""):
        return "—"
    if field == "training_target_mode":
        value = re.sub(r"^(?:Target|Ziel)\s*:\s*", "", text, flags=re.IGNORECASE)
        if value.casefold() in ("error limit", "until error limit", "fehlergrenze", "bis fehlergrenze"):
            return target_value(field, "limit", {}, language)
        match = re.fullmatch(r"(.+?)\s+(epochs?|Epochen?)", value, flags=re.IGNORECASE)
        if match:
            locale = "de" if match[2].casefold() in ("epoche", "epochen") else "en"
            count = _legacy_integer(match[1], locale)
            if count is not None:
                if count == 1:
                    return target_value(field, "one", {}, language)
                return target_value(field, "epochs", {"training_section_epochs": count}, language)
        return text
    if field != "error_limit":
        number = _legacy_integer(text, source_language)
        return target_value(field, number, {}, language) if number is not None else text
    normalized = text.replace(",", ".") if source_language == "de" else text
    # Old decimal fields were not grouped; an ambiguous dotted German value is retained.
    if source_language == "de" and "." in text:
        return text
    if re.fullmatch(r"[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", normalized):
        number = float(normalized)
        if math.isfinite(number) and number > 0:
            return target_value(field, number, {}, language)
    return text


def target_event_presentation(event, language):
    """Render old and new events without modifying the saved journal."""
    rows = target_change_rows(event.get("target_change"), language)
    if rows is None or not rows:
        rows = []
        for label, value in event.get("rows", []):
            field, source_language = FIELD_LABELS.get(str(label).strip().casefold(), (None, None))
            if field is None:
                rows.append((None, str(label).strip(), str(value).strip()))
                continue
            parts = re.split(r"\s*(?:→|->)\s*", str(value).strip())
            rendered = (" → ".join(_legacy_value(field, part, source_language, language) for part in parts)
                        if len(parts) == 2 else str(value).strip())
            rows.append((field, language.text("protocol.param." + field), rendered))
    summary_rows = rows
    if any(key == "training_target_mode" for key, _, _ in rows):
        # Target-mode descriptions already contain their active epoch counts.
        summary_rows = [row for row in rows if row[0] != "training_section_epochs"]
    summary = "; ".join(label + (": " + value if value else "") for _, label, value in summary_rows)
    return (summary or language.text("protocol.table.target_changed"),
            [(label, value) for _, label, value in rows])
