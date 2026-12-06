"""Compact layer grids for the editor, retaining the detailed node positions."""
import math

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsSimpleTextItem

from neurontype import NeuronType


class LayerHeading(QGraphicsSimpleTextItem):
    def __init__(self, text, neurons):
        super().__init__(text)
        self.neurons = neurons
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        font = QFont()
        font.setPointSize(12)
        font.setBold(True)
        self.setFont(font)

    def select_layer(self, extend=False):
        scene = self.scene()
        previous = scene.blockSignals(True)
        try:
            if not extend:
                scene.clearSelection()
            for neuron in self.neurons:
                neuron.setSelected(True)
        finally:
            scene.blockSignals(previous)
        scene.selection_changed()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.select_layer(bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier))
            event.accept()
        else:
            super().mousePressEvent(event)


class CompactNetworkLayout(QObject):
    CELL_SIZE = 42.0
    CELL_SPACING = 8.0
    LAYER_SPACING = 80.0

    @staticmethod
    def columns_for(layer):
        count = len(layer)
        if count == 10 and all(n.neuron_type == NeuronType.OUTPUT for n in layer):
            return 2
        columns = math.ceil(math.sqrt(count))
        if count >= 8 and count & (count - 1) == 0:
            columns = 2 ** math.ceil(math.log2(columns))
        return columns

    def __init__(self, scene):
        super().__init__(scene)
        self.scene = scene
        self.enabled = False
        self.projecting = False
        self.detail_positions = {}
        self.layer_rects = {}
        self.decorations = []
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(60)
        self.timer.timeout.connect(self.rebuild)

    def register(self, neuron):
        self.detail_positions[neuron.id] = QPointF(neuron.pos())
        neuron.position_changed.connect(lambda *_: self.note_position(neuron))
        neuron.set_compact_view(self.enabled)
        self.schedule()

    def note_position(self, neuron):
        if self.enabled and not self.projecting:
            self.detail_positions[neuron.id] = QPointF(neuron.pos())
            self.schedule()

    def project_position(self, neuron):
        if self.enabled:
            return QPointF(self.detail_positions.get(neuron.id, neuron.pos()))
        return QPointF(neuron.pos())

    def schedule(self, *_):
        if self.enabled and not self.projecting:
            self.timer.start()

    def remove_decorations(self):
        for item in self.decorations:
            self.scene.removeItem(item)
        self.decorations.clear()
        self.layer_rects.clear()

    def clear(self):
        self.timer.stop()
        self.remove_decorations()
        self.detail_positions.clear()

    def set_enabled(self, enabled):
        enabled = bool(enabled)
        if enabled == self.enabled:
            self.schedule()
            return
        self.timer.stop()
        neurons = self.scene.network.get_neurons()
        if enabled:
            self.detail_positions = {n.id: QPointF(n.pos()) for n in neurons}
            self.enabled = True
            self.scene.clear_connection_focus()
            self.rebuild()
            return
        self.enabled = False
        self.projecting = True
        previous = self.scene.blockSignals(True)
        try:
            self.remove_decorations()
            for neuron in neurons:
                neuron.set_compact_view(False)
                neuron.setPos(self.detail_positions.get(neuron.id, neuron.pos()))
            self.detail_positions.clear()
            self.scene.bundled_connections.invalidate()
        finally:
            self.scene.blockSignals(previous)
            self.scene.clear_connection_focus()
            self.scene.scene_geometry_changed.emit()
            self.projecting = False

    def rebuild(self):
        if not self.enabled or self.projecting:
            return
        self.timer.stop()
        try:
            layers = self.scene.network.get_topological_layers()
        except ValueError:
            # Cyclic intermediate editor states remain available in detail view.
            return
        layers = [sorted(layer, key=lambda n: n.id) for layer in layers if layer]
        self.projecting = True
        previous = self.scene.blockSignals(True)
        try:
            self.remove_decorations()
            neurons = [n for layer in layers for n in layer]
            existing = {n.id for n in neurons}
            self.detail_positions = {key: point for key, point in self.detail_positions.items()
                                     if key in existing}
            for neuron in neurons:
                self.detail_positions.setdefault(neuron.id, QPointF(neuron.pos()))
                neuron.set_compact_view(True)
            if not neurons:
                return
            points = list(self.detail_positions.values())
            center_x = (min(p.x() for p in points) + max(p.x() for p in points) + 190.0) / 2
            center_y = (min(p.y() for p in points) + max(p.y() for p in points) + 185.0) / 2
            shapes = [(self.columns_for(layer), layer) for layer in layers]
            step = self.CELL_SIZE + self.CELL_SPACING
            grid_widths = [columns * step - self.CELL_SPACING for columns, _ in shapes]
            headings = []
            hidden_index = 0
            for _, layer in shapes:
                types = {n.neuron_type for n in layer}
                if types == {NeuronType.INPUT}:
                    title = self.scene.t("network.compact.inputs")
                elif types == {NeuronType.OUTPUT}:
                    title = self.scene.t("network.compact.outputs")
                else:
                    hidden_index += 1
                    title = self.scene.t("network.compact.hidden", layer=hidden_index)
                headings.append(LayerHeading(f"{title} · {len(layer)}", layer))
            widths = [max(grid_width, heading.boundingRect().width())
                      for grid_width, heading in zip(grid_widths, headings)]
            heights = [math.ceil(len(layer) / columns) * step - self.CELL_SPACING
                       for columns, layer in shapes]
            x = center_x - (sum(widths) + self.LAYER_SPACING * (len(layers) - 1)) / 2
            foreground = QColor(self.scene.color_settings.get("canvas_background", "#ffffff"))
            foreground = QColor("#e7eef5" if foreground.lightness() < 128 else "#243b53")
            for (columns, layer), width, height, grid_width, heading in zip(
                    shapes, widths, heights, grid_widths, headings):
                y = center_y - height / 2
                rect = QRectF(x, y, width, height)
                for index, neuron in enumerate(layer):
                    neuron.setPos(x + (width - grid_width) / 2 + index % columns * step,
                                  y + index // columns * step)
                    self.layer_rects[neuron.id] = QRectF(rect)
                heading.setBrush(QBrush(foreground))
                heading.setPos(x, y - 33)
                heading.setToolTip(self.scene.t("network.compact.select_layer"))
                self.scene.addItem(heading)
                frame = QGraphicsRectItem(rect.adjusted(-10, -41, 10, 10))
                pen = QPen(foreground, 1)
                pen.setCosmetic(True)
                frame.setPen(pen)
                frame.setBrush(Qt.BrushStyle.NoBrush)
                frame.setZValue(-2)
                frame.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.scene.addItem(frame)
                self.decorations.extend((heading, frame))
                x += width + self.LAYER_SPACING
            self.scene.bundled_connections.invalidate()
        finally:
            self.scene.blockSignals(previous)
            self.scene.scene_geometry_changed.emit()
            self.projecting = False
