"""Author-only application-view export shared by the tool and standalone launcher."""
from __future__ import annotations
import base64
from copy import deepcopy
import html
import json
import math
from pathlib import Path
import re

WEB_DIRECTORY = Path(__file__).resolve().parent / "applicationexport_web"


def model_from_dialog(dialog):
    """Capture the visible, possibly unsaved application without saving the project."""
    layout = deepcopy(dialog.layout_state())
    image = dialog.background_item.pixmap().toImage().copy() if dialog.background_item is not None else None
    project = getattr(dialog, "project_file_path", None)
    directory = getattr(dialog, "project_directory", None)
    title = Path(project).stem if project else (Path(directory).name if directory else dialog.tr("Neues Projekt", "New project"))
    language = getattr(dialog.language, "current_language", "de")
    return snapshot_model(dialog.network, dialog.input_columns, dialog.output_columns,
        dialog.records, layout, title=title, language=language,
        input_array=dialog.input_array, color_settings=dialog.color_settings,
        uncertainty_settings=dialog.uncertainty_settings, background_image=image)


def save_current_view(dialog):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox
    from language import LanguageManager
    import authorhtmlexport
    text = (dialog.language or LanguageManager("de")).text
    button = getattr(dialog, "save_html_button", None)
    try:
        project = getattr(dialog, "project_file_path", None)
        project_directory = Path(project).resolve().parent if project else dialog.project_directory
        directory = Path(project_directory) / "exporte" if project_directory is not None else None
        if directory is not None:
            directory.mkdir(parents=True, exist_ok=True)
        title = Path(project).stem if project else (Path(project_directory).name if project_directory else "NeuronNet")
        suffix = dialog.tr("Anwenden", "Application")
        filename = normalize_export_path(f"{title}_{suffix}.htm").name
        selected = authorhtmlexport.choose_html_path(dialog,
            dialog.tr("Anwendungsansicht als HTML exportieren", "Export application view as HTML"),
            directory or "", text("forward.html.filter"), filename)
        if not selected:
            return
        target = normalize_export_path(selected)
        if target != Path(selected) and target.exists():
            answer = QMessageBox.question(dialog,
                dialog.tr("HTML-Datei überschreiben?", "Overwrite HTML file?"),
                dialog.tr("Diese Datei existiert bereits:\n{file}\n\nÜberschreiben?",
                          "This file already exists:\n{file}\n\nOverwrite?").format(file=target),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        enabled = button.isEnabled() if button is not None else False
        if button is not None:
            button.setEnabled(False)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            model = model_from_dialog(dialog)
            target.parent.mkdir(parents=True, exist_ok=True)
            authorhtmlexport.write_html_file(target, render_html(model))
        finally:
            QApplication.restoreOverrideCursor()
            if button is not None:
                button.setEnabled(enabled)
        authorhtmlexport.offer_open_html(dialog, text, target)
    except (OSError, ValueError, ArithmeticError, TypeError) as error:
        QMessageBox.critical(dialog, text("data.message.save_error_title"), str(error))

def normalize_export_path(path):
    path = Path(path)
    return path.with_name(path.name.replace(" ", "-"))

def image_uri(image):
    from PySide6.QtCore import QBuffer, QIODevice
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise ValueError("Bild konnte nicht eingebettet werden / Could not embed image")
    return "data:image/png;base64," + base64.b64encode(bytes(buffer.data())).decode("ascii")

def shape_image(data):
    """Use the original painter for all shapes and standard symbols, including rotation."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QGraphicsScene
    from graphicalexperimentdialog import DesignShapeItem
    scene = QGraphicsScene()
    item = DesignShapeItem(data["type"], data.get("width", 160), data.get("height", 90), data)
    item.editable = False
    item.setPos(float(data.get("x", 0)), float(data.get("y", 0)))
    scene.addItem(item)
    rect = item.sceneBoundingRect().adjusted(-2, -2, 2, 2)
    if rect.width() <= 0 or rect.height() <= 0:
        raise ValueError("Ungültige Formgröße / Invalid shape size")
    ratio = min(2.0, 4096 / max(rect.width(), rect.height()))
    image = QImage(max(1, math.ceil(rect.width() * ratio)), max(1, math.ceil(rect.height() * ratio)), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scene.render(painter, QRectF(0, 0, image.width(), image.height()), rect)
    painter.end()
    return dict(kind="image", x=rect.x(), y=rect.y(), width=rect.width(), height=rect.height(), layer=data.get("layer", 0), src=image_uri(image), alt="")

def validate_geometry(data):
    for key in ("x", "y", "width", "height", "layer"):
        value = data.get(key, 0)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Ungültige Elementgeometrie / Invalid geometry: {key}")
    if data.get("width", 1) <= 0 or data.get("height", 1) <= 0:
        raise ValueError("Ungültige Elementgröße / Invalid element size")

def visible_characteristics(layout, input_columns, output_columns):
    """Match CurveController's visibility without removing stored layout cards.

    The tool retains a card's requested visibility while temporarily hiding it
    for an incompatible network or missing mapping. Such cards are not part of
    the displayed application and must not require samples during export.
    """
    if len(input_columns) != 1 or input_columns[0].get("data_type") == "binary":
        return []
    input_id = input_columns[0]["neuron"].id
    output_ids = {m["neuron"].id for m in output_columns if m.get("data_type") != "binary"}
    return [curve for curve in layout.get("characteristics", [])
            if curve.get("visible", True)
            and curve.get("settings", {}).get("input_id") == input_id
            and curve.get("settings", {}).get("output_id") in output_ids]


def snapshot_model(network, input_columns, output_columns, records, layout, *,
                   title, language="de", input_array=None, color_settings=None,
                   uncertainty_settings=None, background_image=None):
    """Export through a detached model; never evaluate on the displayed network."""
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from forwardcalibrationdialog import ForwardCalibrationDialog
    from language import LanguageManager
    from mathematicsdialog import MathematicsDialog
    from trainingdataio import TrainingDataIO
    if QApplication.instance() is None:
        raise RuntimeError("QApplication required")
    validation = network.validate_network()
    if not validation["valid"]:
        raise ValueError("\n".join(validation["errors"]))
    network = MathematicsDialog.clone_network(network, copy_optimizer=False)
    network.trainer.visual_updates_enabled = False
    layout = deepcopy(layout)
    def remap(columns):
        return [dict({key: deepcopy(value) for key, value in column.items() if key != "neuron"},
                     neuron=network.get_neuron(column["neuron"].id)) for column in columns]
    mappings = {"input": remap(input_columns), "output": remap(output_columns)}
    dialog = ForwardCalibrationDialog(network, mappings["input"], mappings["output"],
        records=deepcopy(records), input_array=deepcopy(input_array),
        language_manager=LanguageManager(language), color_settings=deepcopy(color_settings or {}),
        uncertainty_settings=deepcopy(uncertainty_settings))
    try:
        raw_html = dialog.as_html()
        model = json.loads(re.search(r'<script type="application/json" id="model">(.*?)</script>', raw_html, re.S).group(1))
        elements, by_id = [], {}
        order = network.get_topological_order()
        slots = {n.id: i for i, n in enumerate(order)}
        for role, entries in (("input", model["inputs"]), ("output", model["outputs"])):
            for entry, mapping in zip(entries, mappings[role]):
                nid = mapping["neuron"].id
                by_id[nid] = entry
                entry["id"] = nid
                entry["name"] = str(mapping.get("name") or mapping["neuron"].name)
                calibration = TrainingDataIO.normalize_calibration(mapping.get("calibration"))
                if role == "output" and not entry["binary"] and calibration["mode"] in ("minmax_0_1", "minmax_minus1_1"):
                    entry["minimum"], entry["maximum"] = calibration["source_min"], calibration["source_max"]
                value = layout.get("input_values", {}).get(str(nid))
                if role == "input" and isinstance(value, (int, float)) and math.isfinite(value):
                    entry["value"] = min(entry["maximum"], max(entry["minimum"], value))
                key = f"{role}:{nid}"
                geometry = layout.get("cards", {}).get(key)
                if geometry and geometry.get("visible", True):
                    mode = layout.get(role + "_displays", {}).get(key, "slider" if role == "input" else "bar")
                    if mode not in ("slider", "slider_vertical", "dial", "bar", "bar_vertical", "pointer", "binary"):
                        raise ValueError(f"Unbekannte Anzeige / Unsupported display: {mode}")
                    elements.append(dict(geometry, kind=role, slot=entry["slot"], mode=mode))
        background = layout.get("background")
        if background:
            image = QImage(background_image)
            if image.isNull():
                raise ValueError("Hintergrundbild ist nicht lesbar / Cannot read background")
            scale = float(background.get("scale", 1))
            elements.append(dict(kind="image", src=image_uri(image), alt="", layer=-100, x=background.get("x", 0), y=background.get("y", 0), width=image.width()*scale, height=image.height()*scale))
        for shape in layout.get("shapes", []):
            if shape.get("type") not in ("line", "curve", "rectangle", "ellipse", "icon"):
                raise ValueError(f"Unbekannte Form / Unsupported shape: {shape.get('type')}")
            elements.append(shape_image(shape))
        for comment in layout.get("comments", []):
            elements.append(dict(comment, kind="comment"))
        array = layout.get("input_array_element")
        if array and array.get("visible", True) and model.get("inputArray"):
            model["inputArray"].update(rows=input_array["rows"], title=array.get("title") or model["inputArray"]["title"])
            elements.append(dict(array, kind="array"))
        network_view = layout.get("network_view_element")
        if network_view and network_view.get("visible", True):
            elements.append(dict(network_view, kind="network"))
        curves = visible_characteristics(layout, mappings["input"], mappings["output"])
        if curves and not model.get("characteristic"):
            raise ValueError("Die gespeicherte Kennlinie ist mit diesem Netz nicht verfügbar. / Characteristic unavailable.")
        for curve in curves:
            entry = by_id[curve["settings"]["output_id"]]
            elements.append(dict(curve, kind="curve", outputSlot=entry["slot"]))
        for element in elements:
            validate_geometry(element)
        if not elements:
            raise ValueError("Keine sichtbaren Elemente / No visible elements")
        left = min(e["x"] for e in elements)-16
        top = min(e["y"] for e in elements)-16
        right = max(e["x"]+e["width"] for e in elements)+16
        bottom = max(e["y"]+e["height"] for e in elements)+16
        model.update(title=title, language=language, elements=elements,
            networkColors={key: value for key, value in (color_settings or {}).items() if key in ("positive_weight", "negative_weight", "neutral_weight")},
            canvas=dict(x=left, y=top, width=right-left, height=bottom-top, color=layout.get("background_color", "#f5f5f5")),
            networkNodes=[dict(id=n.id, name=n.name, slot=slots[n.id], type=n.neuron_type.value) for n in order],
            layers=[[slots[n.id] for n in layer] for layer in network.get_topological_layers() if layer])
        model["text"].update(clear="Löschen" if language == "de" else "Clear", reset="Eingaben zurücksetzen" if language == "de" else "Reset inputs", fit="Alles zeigen" if language == "de" else "Show all", networkLimit="Die vereinfachte Netzwerkansicht ist auf 50 Neuronen begrenzt." if language == "de" else "The simplified network view is limited to 50 neurons.")
        return model
    finally:
        dialog.deleteLater()

def render_html(model):
    data = json.dumps(model, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    page = (WEB_DIRECTORY / "index.html").read_text(encoding="utf-8")
    css = "\n".join((WEB_DIRECTORY / name).read_text(encoding="utf-8") for name in ("application.css", "readability.css"))
    for key, value in (("TITLE", html.escape(model["title"])), ("LANG", model["language"]), ("CSS", css), ("SCRIPT", (WEB_DIRECTORY / "application.js").read_text(encoding="utf-8")), ("MODEL", data)):
        page = page.replace("@@"+key+"@@", value)
    return page
