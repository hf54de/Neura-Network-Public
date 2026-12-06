"""Bound Qt tooltips to their owning window without changing source tooltip text."""
from __future__ import annotations
import weakref
import re
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QTextCursor, QTextDocument, QTextLayout, QTextOption
from PySide6.QtWidgets import QApplication, QLabel, QToolTip, QWidget


def owner_window(widget):
    window = widget.window()
    proxy = window.graphicsProxyWidget()
    if proxy is not None and proxy.scene() is not None:
        views = proxy.scene().views()
        if views:
            return views[0].window()
    return window


def wrap_plain(text, font, width):
    """Use Qt's word/grapheme layout, including long paths and Unicode."""
    paragraphs = []
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    for paragraph in text.split("\n"):
        layout = QTextLayout(paragraph, font)
        layout.setTextOption(option)
        encoded = paragraph.encode("utf-16-le")
        lines = []
        layout.beginLayout()
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(max(1, width))
            start, end = line.textStart(), line.textStart() + line.textLength()
            lines.append(encoded[start*2:end*2].decode("utf-16-le"))
        layout.endLayout()
        paragraphs.append("\n".join(lines))
    return "\n".join(paragraphs)


def wrap_rich(text, font, width):
    document = QTextDocument()
    document.setDefaultFont(font)
    option = document.defaultTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    document.setDefaultTextOption(option)
    document.setHtml(text)
    document.setDocumentMargin(0)
    document.setTextWidth(max(1, width))
    document.size()  # Lay out all blocks before collecting soft line breaks.
    positions = []
    block = document.begin()
    while block.isValid():
        layout = block.layout()
        for index in range(1, layout.lineCount()):
            positions.append(block.position() + layout.lineAt(index).textStart())
        block = block.next()
    for position in reversed(positions):
        cursor = QTextCursor(document)
        cursor.setPosition(position)
        cursor.insertText("\u2028")
    return document.toHtml()


class TooltipBounds(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.owner = None
        self.label = None
        self.original = self.rendered = None
        self.rich = False
        self.key = None
        self.adjusting = False
        app.installEventFilter(self)

    def remember(self, widget):
        if isinstance(widget, QWidget) and widget.windowType() != Qt.WindowType.ToolTip:
            self.owner = weakref.ref(owner_window(widget))

    def eventFilter(self, watched, event):
        if self.adjusting:
            return False
        try:
            kind = event.type()
            if kind == QEvent.Type.ToolTip and isinstance(watched, QWidget):
                self.remember(watched)
            if isinstance(watched, QLabel) and watched.windowType() == Qt.WindowType.ToolTip:
                if kind in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.LayoutRequest,
                            QEvent.Type.FontChange) and not watched.isHidden():
                    self.constrain(watched)
            elif kind in (QEvent.Type.Resize, QEvent.Type.Move) and self.label is not None:
                label = self.label
                if label is not None and label.isVisible():
                    self.constrain(label)
        except (RuntimeError, ReferenceError):
            # A tooltip or its owning dialog can be destroyed during event delivery.
            pass
        return False

    def constrain(self, label):
        app = QApplication.instance()
        window = self.owner() if self.owner is not None else None
        if window is None:
            window = app.activeWindow() or label.parentWidget()
        if window is None or window.windowType() == Qt.WindowType.ToolTip:
            return
        window = owner_window(window)
        bounds = QRect(window.mapToGlobal(QPoint()), window.size())
        screen = window.screen().availableGeometry()
        bounds = bounds.intersected(screen).adjusted(6, 0, -6, 0)
        width = max(1, bounds.width())
        same_label = self.label is label
        if not same_label or label.text() != self.rendered:
            self.original = label.text()
            self.rich = (label.textFormat() == Qt.TextFormat.RichText or
                         (label.textFormat() == Qt.TextFormat.AutoText
                          and re.match(r"\s*<(?:html|qt|p|div|b|i|br|table|span|a|strong|em|ul|ol|li)(?:[\s>/])", self.original, re.I) is not None))
            self.key = None
        # Retain the Python wrapper: Qt owns the tooltip's C++ lifetime, but
        # a weak wrapper can disappear while the native tooltip is still shown.
        self.label = label
        key = (self.original, self.rich, width, label.font().toString())
        self.adjusting = True
        try:
            if key != self.key:
                # Leave room for native tooltip margins, frame and style padding.
                padding = label.contentsMargins().left() + label.contentsMargins().right()
                content_width = max(1, width - padding - 16)
                self.rendered = (wrap_rich(self.original, label.font(), content_width) if self.rich
                                 else wrap_plain(self.original, label.font(), content_width))
                label.setWordWrap(True)
                label.setMaximumWidth(width)
                label.setText(self.rendered)
                label.adjustSize()
                self.key = key
            x = max(bounds.left(), min(label.x(), bounds.right()-label.width()+1))
            y = max(screen.top(), min(label.y(), screen.bottom()-label.height()+1))
            label.move(x, y)
        finally:
            self.adjusting = False


def install_tooltip_bounds(app=None):
    app = app or QApplication.instance()
    if app is None:
        return None
    if not hasattr(app, "_neuronnet_tooltip_bounds"):
        app._neuronnet_tooltip_bounds = TooltipBounds(app)
    return app._neuronnet_tooltip_bounds


def show_tooltip(position, text, widget=None, *args):
    controller = install_tooltip_bounds()
    if controller is not None and widget is not None:
        controller.remember(widget)
    QToolTip.showText(position, text, widget, *args)
