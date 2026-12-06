"""Visible project loading, with file validation outside the GUI thread."""
import time
from PySide6.QtCore import QEventLoop, QThread, Signal, Qt, QObject, Slot
from PySide6.QtWidgets import QApplication, QProgressDialog
from projectio import ProjectIO


class ProjectReader(QThread):
    phase_changed = Signal(str)

    def __init__(self, path, translator):
        super().__init__()
        self.path, self.translator = path, translator
        self.result = self.error = None

    def run(self):
        try:
            self.result = ProjectIO.load_project(self.path, translator=self.translator,
                                                progress=self.phase_changed.emit)
        except Exception as error:
            self.error = error


class LoadingDialog(QProgressDialog):
    def reject(self):
        pass

    def closeEvent(self, event):
        event.ignore()


class TrainingRunProgress:
    """Shared busy indicator across history restoration and result rebuilding."""

    def __init__(self, parent, language):
        self.parent = parent
        self.language = language
        self.dialog = None

    def __enter__(self):
        existing = getattr(self.parent, "_training_run_progress", None)
        if existing is not None:
            return existing
        self.dialog = LoadingDialog(self.parent)
        self.dialog.setWindowTitle(self.language.text("history.progress.title"))
        self.dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.dialog.setCancelButton(None)
        self.dialog.setAutoClose(False)
        self.dialog.setAutoReset(False)
        self.dialog.setMinimumDuration(0)
        self.dialog.setMinimumWidth(430)
        self.dialog.setRange(0, 0)
        self.parent._training_run_progress = self
        self.phase("history.progress.check")
        return self

    def phase(self, key):
        self.dialog.setRange(0, 0)
        self.dialog.setLabelText(self.language.text(key))
        self.dialog.show()
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def hide(self):
        self.dialog.hide()

    def records(self, done, total):
        self.dialog.setRange(0, max(1, total))
        self.dialog.setLabelText(self.language.text(
            "training.open.progress.metrics", done=done, total=total))
        self.dialog.setValue(done)
        self.dialog.show()
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def __exit__(self, *args):
        if self.dialog is not None:
            self.dialog.hide()
            self.dialog.deleteLater()
            self.parent._training_run_progress = None


class ProjectLoadProgress(QObject):
    def __init__(self, parent, language):
        super().__init__(parent)
        self.language = language
        self.dialog = LoadingDialog(parent)
        self.dialog.setWindowTitle(language.text("project.loading.title"))
        self.dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.dialog.setCancelButton(None)
        self.dialog.setAutoClose(False)
        self.dialog.setAutoReset(False)
        self.dialog.setMinimumDuration(0)
        self.dialog.setMinimumWidth(430)
        self.window = parent
        self.loaded = False
        self.scene = getattr(parent, "scene", None)
        self.saved_weight_labels = None
        self.total = self.done = 0
        self.last_update = 0

    def __enter__(self):
        if self.window is not None and hasattr(self.window, "view"):
            self.window._project_load_in_progress = True
            viewport = self.window.view.viewport()
            # A second open can begin before the previous deferred fit ran.
            # Preserve the original visibility until a fitted view is revealed.
            if getattr(self.window, "_loading_viewport_visibility", None) is None:
                self.window._loading_viewport_visibility = not viewport.isHidden()
            viewport.hide()
        self.phase("project.loading.read")
        self.dialog.show()
        self.dialog.raise_()
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        return self

    def __exit__(self, *args):
        self.restore_weight_labels()
        self.dialog.hide()
        self.dialog.deleteLater()
        if self.window is not None and hasattr(self.window, "view"):
            self.window._project_load_in_progress = False
            if self.loaded and not args[0]:
                # Keep the unfitted scene hidden while the final layout settles.
                self.window.schedule_loaded_project_fit()
            else:
                self.window.restore_loading_viewport()

    def restore_weight_labels(self):
        if self.saved_weight_labels is not None:
            visible = self.saved_weight_labels
            self.saved_weight_labels = None
            self.scene.set_weight_labels_visible(visible)

    @Slot(str)
    def phase(self, key):
        if key == "project.loading.view":
            self.restore_weight_labels()
        self.dialog.setRange(0,0)
        self.dialog.setLabelText(self.language.text(key))
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def read(self, path):
        reader = ProjectReader(path, self.language.text)
        loop = QEventLoop()
        reader.phase_changed.connect(self.phase, Qt.ConnectionType.QueuedConnection)
        reader.finished.connect(loop.quit)
        reader.start()
        loop.exec()
        reader.wait()
        if reader.error is not None:
            self.dialog.hide()
            raise reader.error
        return reader.result

    def begin(self, total):
        if self.scene is not None:
            self.saved_weight_labels = self.scene.weight_labels_visible
            self.scene.set_weight_labels_visible(False)
        self.total, self.done = total, 0
        self.dialog.setRange(0,max(1,total))
        self.dialog.setValue(0)

    def advance(self):
        self.done += 1
        now = time.monotonic()
        if now-self.last_update < .08 and self.done != self.total:
            return
        self.last_update = now
        self.dialog.setLabelText(self.language.text("project.loading.count",done=self.done,total=self.total))
        self.dialog.setValue(self.done)
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
