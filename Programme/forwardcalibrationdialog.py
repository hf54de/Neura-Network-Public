# -------------------------------------------------------------------------------------------------
# Datei: forwardcalibrationdialog.py
# Zweck: Ermöglicht interaktive Experimente und Vorwärtsberechnungen mit Rohwerten.
# Letzte Änderung: 03.10.2026
# Copyright © 2026 Helwig Fülling
# Licensed under the GNU General Public License v3.0
# -------------------------------------------------------------------------------------------------
import copy
import math
from pathlib import Path
from threading import Event

from PySide6.QtCore import QEvent, QObject, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSizePolicy,
    QStackedWidget,
    QHBoxLayout,
    QVBoxLayout,
    QWidget
)

from buildfeatures import author_html_export
from trainingdataio import TrainingDataIO
from applicationcurve import COLORS, CurvePlot, nice_ticks, sample_slice
from graphicalexperimentdialog import (
    GraphicalExperimentDialog,
    show_yellow_information_dialog,
    calculate_forward_snapshot,
)
from numberformat import format_number
from language import LanguageManager


def format_range_value(value):
    """Formatiert Bereichsgrenzen kompakt mit höchstens zwei Dezimalstellen."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)

    if math.isfinite(number) and number != 0.0 and abs(number) < 0.01:
        mantissa, exponent = f"{number:.2e}".split("e")
        mantissa = mantissa.rstrip("0").rstrip(".")
        return f"{mantissa}e{int(exponent):+d}"

    if math.isfinite(number):
        return f"{number:.2f}".rstrip("0").rstrip(".")

    return str(number)


def create_range_labels(minimum, maximum, font):
    """Erzeugt getrennte Beschriftungen für die drei Bereichsspalten."""
    minimum_label = QLabel(str(minimum))
    separator_label = QLabel("…")
    maximum_label = QLabel(str(maximum))
    for label in (minimum_label, separator_label, maximum_label):
        label.setFont(font)

    minimum_label.setAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    separator_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    maximum_label.setAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    return minimum_label, separator_label, maximum_label


from inputsteps import SteppedInputMixin, configure_editor, configure_slider, slider_value, sync_slider


class CompactDoubleSpinBox(SteppedInputMixin, QDoubleSpinBox):
    """Dezimalfeld ohne überflüssige Endnullen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(22)

    def textFromValue(self, value):
        text = super().textFromValue(value)
        decimal_point = self.locale().decimalPoint()

        if decimal_point in text:
            integer, fraction = text.split(decimal_point, 1)
            digits = max(2, self._input_grid.decimals) if getattr(self, "_input_grid", None) else 2
            fraction = fraction[:digits].rstrip("0")
            text = (
                integer + decimal_point + fraction
                if fraction
                else integer
            )

        return text


from binarystatecolors import state_palette
from binaryuncertainty import normalize_limits, is_uncertain, warning_style, warning_text

def binary_presentation_colors(colors, active):
    return state_palette(colors, active, (
        "#31834a" if active else "#8c969f",
        "#dff3e4" if active else "#eef1f3",
        "#185f30" if active else "#46515a",
    ))


class BinaryToggleButton(QPushButton):
    """Ruhiger, eindeutig beschrifteter Ein-/Aus-Schalter."""

    def __init__(self, language, checked=False, parent=None, color_settings=None):
        super().__init__(parent)
        self.language = language
        self.color_settings = dict(color_settings or {})
        self.setCheckable(True)
        self.setFixedHeight(20)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.toggled.connect(self.update_presentation)
        self.setChecked(bool(checked))
        self.update_presentation(self.isChecked())

    def update_presentation(self, checked):
        self.setText(
            ("● " if checked else "○ ")
            + self.language.text("binary.on" if checked else "binary.off")
        )
        self.setStyleSheet(
            "QPushButton { padding: 2px 10px; border-radius: 5px; "
            "border: 1px solid %s; background: %s; color: %s; "
            "font-weight: 600; } QPushButton:hover { border-color: #4f788f; }"
            % binary_presentation_colors(self.color_settings, checked)
        )

    def numeric_value(self):
        return 1.0 if self.isChecked() else 0.0


class BinaryStateLabel(QLabel):
    """Nicht bedienbare binäre Ergebnisanzeige."""

    def __init__(self, language, parent=None, color_settings=None):
        super().__init__(parent)
        self.language = language
        self.color_settings = dict(color_settings or {})
        self.setMinimumWidth(105)
        self.setFixedHeight(18)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_state(False)

    def set_state(self, state, uncertain=False, tooltip=""):
        state = bool(state)
        self.setText(
            ("● " if state else "○ ")
            + self.language.text("binary.on" if state else "binary.off")
        )
        self.setStyleSheet(
            "QLabel { padding: 1px 6px; border-radius: 4px; "
            "border: 1px solid %s; background: %s; color: %s; "
            "font-weight: 600; }"
            % binary_presentation_colors(self.color_settings, state)
        )
        self.setToolTip(tooltip if uncertain else "")
        if uncertain:
            self.setText("⚠ " + self.language.text("binary.on" if state else "binary.off") +
                         (" · Unklar" if self.language.current_language == "de" else " · Uncertain"))
            self.setStyleSheet(warning_style(self.color_settings))


class BinaryArrayPaintController(QObject):
    """Schaltet jedes mit gedrückter Maustaste neu betretene Rasterfeld um."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.buttons = set()
        self.last_button = None
        self.press_started_on_button = False
        self.application = QApplication.instance()
        self.filter_installed = False
        if self.application is not None:
            self.application.installEventFilter(self)
            self.filter_installed = True

    def deactivate(self):
        """Meldet den globalen Mausfilter beim Schließen wieder ab."""

        if self.filter_installed and self.application is not None:
            self.application.removeEventFilter(self)
        self.filter_installed = False
        self.buttons.clear()
        self.last_button = None
        self.press_started_on_button = False

    def set_buttons(self, buttons):
        self.buttons = set(buttons)
        self.last_button = None

    def button_at(self, event):
        position = event.globalPosition().toPoint()
        widget = QApplication.widgetAt(position)
        return widget if widget in self.buttons else None

    def eventFilter(self, watched, event):
        event_type = event.type()
        if (
            event_type == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
        ):
            button = self.button_at(event)
            self.last_button = button
            self.press_started_on_button = button is not None
            if button is not None:
                button.setChecked(not button.isChecked())
                return True
        elif event_type == QEvent.Type.MouseMove:
            if not QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
                self.last_button = None
                return False
            button = self.button_at(event)
            if button is not self.last_button:
                self.last_button = button
                if button is not None:
                    button.setChecked(not button.isChecked())
        elif (
            event_type == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            suppress_release = self.press_started_on_button
            self.last_button = None
            self.press_started_on_button = False
            return suppress_release
        return False

class AnalogOutputBar(QProgressBar):
    """Gefüllte, nicht bedienbare analoge Ergebnisanzeige."""

    def __init__(self, language, minimum, maximum, parent=None):
        super().__init__(parent)
        self.language = language
        self.raw_minimum = float(minimum)
        self.raw_maximum = float(maximum)
        self.setRange(0, 1000)
        self.setMinimumWidth(130)
        self.setFixedHeight(18)
        self.setTextVisible(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_result(self, value):
        value = float(value)
        outside = (
            value < self.raw_minimum
            or value > self.raw_maximum
        )
        if self.raw_maximum > self.raw_minimum:
            position = round(
                (value - self.raw_minimum)
                / (self.raw_maximum - self.raw_minimum)
                * self.maximum()
            )
        else:
            position = self.minimum()
        self.setValue(max(self.minimum(), min(self.maximum(), position)))
        self.setToolTip(
            self.language.text(
                "forward.output.outside_range"
                if outside
                else "forward.output.within_range"
            )
        )
        self.setStyleSheet(
            "QProgressBar { border: 2px solid %s; border-radius: 4px; "
            "background: #eeeeee; } "
            "QProgressBar::chunk { background: %s; border-radius: 2px; }"
            % (
                "#c62828" if outside else "#8c969f",
                "#c62828" if outside else "#c51d24"
            )
        )


class ForwardCalibrationDialog(QDialog):
    """Manuelle Vorwärtsberechnung mit kalibrierten Rohwerten."""

    INITIAL_WIDTH = 700
    LIST_VISIBLE_DATA_ROWS = 12

    calculation_updated = Signal()

    SHARED_COLUMN_WIDTHS = (95, 130, 105, 75)
    VALUE_COLUMN_MINIMUM = 130

    def __init__(
        self,
        network,
        input_columns,
        output_columns,
        records=None,
        file_path=None,
        input_array=None,
        training_document=None,
        parent=None,
        language_manager=None,
        color_settings=None,
        uncertainty_settings=None,
        project_file_path=None,
    ):
        super().__init__(parent)

        self.language = language_manager or LanguageManager()
        self.color_settings = dict(color_settings or {})
        self.uncertainty_settings = normalize_limits(uncertainty_settings)
        self.network = network
        self.input_columns = input_columns
        self.output_columns = output_columns
        self.records = list(records or [])
        self.file_path = file_path
        self.project_file_path = Path(project_file_path) if project_file_path else None
        self.input_array = input_array if isinstance(input_array, dict) else None
        self.training_document = (
            copy.deepcopy(training_document)
            if isinstance(training_document, dict)
            else None
        )
        self.training_document_modified = False
        self.array_view_active = False
        self.array_buttons = {}
        self.input_widgets = []
        self.output_widgets = []
        self.calculation_performed = False
        self.experimental_binary_mode = False
        self.initial_width_pending = True
        self.has_binary_columns = any(
            mapping.get("data_type") == "binary"
            for mapping in self.output_columns
        )

        self.setWindowTitle(
            self.language.text("forward.window.title")
        )
        self.setModal(True)
        self.resize(
            self.INITIAL_WIDTH,
            420
        )

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(12, 12, 12, 12)
        self.main_layout.setSpacing(10)

        self.info_label = QLabel(self.language.text("forward.info"))
        self.info_label.setWordWrap(True)
        self.info_label.setMinimumWidth(0)
        self.info_label.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed
        )
        self.main_layout.addWidget(self.info_label)

        self.calibration_source_label = None
        if self.file_path:
            self.calibration_source_label = QLabel()
            self.calibration_source_label.setMinimumWidth(0)
            self.calibration_source_label.setSizePolicy(
                QSizePolicy.Policy.Preferred,
                QSizePolicy.Policy.Fixed
            )
            self.calibration_source_label.setToolTip(
                self.language.text(
                    "forward.calibration_source",
                    file_path=self.file_path
                )
            )
            self.main_layout.addWidget(self.calibration_source_label)
            self.update_calibration_source_label()

        self.fixed_font = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.FixedFont
        )

        # Ein- und Ausgaben erhalten weiter unten jeweils einen eigenen
        # Scrollbereich. Ein zusätzlicher gemeinsamer Scrollbereich würde nur
        # einen dritten, inhaltlich bedeutungslosen Scrollbalken erzeugen.
        self.content_widget = QWidget(self)
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(10)

        self.input_group = QGroupBox(
            self.language.text("forward.inputs.group")
        )
        self.input_layout = QGridLayout(self.input_group)
        self.input_layout.setVerticalSpacing(7)
        self.input_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.input_group.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.input_layout.addWidget(
            QLabel(self.language.text("forward.column.neuron")), 0, 0
        )
        self.input_layout.addWidget(
            QLabel(self.language.text("forward.column.raw_value")), 0, 1
        )
        self.input_layout.addWidget(
            QLabel(self.language.text("forward.column.internal_x")), 0, 2
        )
        self.input_layout.addWidget(
            QLabel(self.language.text("forward.column.scaling")), 0, 3
        )
        input_range_header = QLabel(
            self.language.text("forward.column.allowed_range")
        )
        input_range_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.input_layout.addWidget(input_range_header, 0, 4, 1, 3)
        self.input_layout.addWidget(
            QLabel(self.language.text("forward.column.slider")), 0, 7
        )
        for row, mapping in enumerate(self.input_columns, start=1):
            self.input_layout.setRowMinimumHeight(row, 22)
            is_binary = mapping.get("data_type") == "binary"
            unit = str(mapping.get("unit", "")).strip()

            try:
                raw_value = TrainingDataIO.unscale_value(
                    mapping["neuron"].input_value,
                    mapping["calibration"],
                    self.language.text
                )
            except (TypeError, ValueError):
                raw_value = 0.0

            if is_binary:
                input_widget = BinaryToggleButton(
                    self.language, raw_value > 0.5, color_settings=self.color_settings
                )
                minimum, maximum = 0.0, 1.0
                experimental_widget = CompactDoubleSpinBox()
                experimental_widget.setRange(0.0, 1.0)
                experimental_widget.setDecimals(4)
                experimental_widget.setSingleStep(0.01)
                experimental_widget.setKeyboardTracking(False)
                experimental_widget.setFont(self.fixed_font)
                experimental_widget.setValue(max(0.0, min(1.0, raw_value)))
                raw_stack = QStackedWidget()
                raw_stack.setFixedHeight(20)
                raw_stack.addWidget(input_widget)
                raw_stack.addWidget(experimental_widget)

                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setMinimumWidth(150)
                slider.setRange(0, 1000)
                slider_stack = QStackedWidget()
                slider_stack.setFixedHeight(20)
                empty_slider_label = QLabel("–")
                empty_slider_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                slider_stack.addWidget(empty_slider_label)
                slider_stack.addWidget(slider)
                raw_display_widget = raw_stack
                slider_display_widget = slider_stack
            else:
                experimental_widget = None
                raw_stack = None
                slider_stack = None
                input_widget = CompactDoubleSpinBox()
                minimum, maximum = self.training_range(
                    mapping["column_index"]
                )
                input_widget.setRange(minimum, maximum)
                input_widget.setDecimals(10)
                input_widget.setKeyboardTracking(False)
                input_widget.setSingleStep(
                    self.training_step(mapping["column_index"])
                )
                minimum, maximum = configure_editor(input_widget, mapping, minimum, maximum)
                input_widget.setFont(self.fixed_font)
                if unit:
                    input_widget.setSuffix(f" {unit}")
                input_widget.setValue(raw_value)
                slider = QSlider(Qt.Orientation.Horizontal)
                slider.setMinimumWidth(150)
                slider_steps = 1000 if maximum > minimum else 0
                slider.setRange(0, slider_steps)
                slider.setEnabled(slider_steps > 0)
                configure_slider(slider, getattr(input_widget, "_input_grid", None))
                raw_display_widget = input_widget
                slider_display_widget = slider

            internal_label = QLabel()
            internal_label.setFont(self.fixed_font)
            calibration_label = QLabel(
                self.format_calibration(mapping["calibration"])
            )
            range_labels = create_range_labels(
                format_range_value(minimum) if not is_binary else "0",
                format_range_value(maximum) if not is_binary else "1",
                self.fixed_font,
            )

            self.input_layout.addWidget(
                QLabel(mapping["neuron"].name), row, 0
            )
            self.input_layout.addWidget(raw_display_widget, row, 1)
            self.input_layout.addWidget(internal_label, row, 2)
            self.input_layout.addWidget(calibration_label, row, 3)
            self.input_layout.addWidget(
                range_labels[0], row, 4,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            )
            self.input_layout.addWidget(
                range_labels[1], row, 5, Qt.AlignmentFlag.AlignCenter,
            )
            self.input_layout.addWidget(
                range_labels[2], row, 6,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            )
            self.input_layout.addWidget(slider_display_widget, row, 7)

            widget_data = {
                    "mapping": mapping,
                    "input_widget": input_widget,
                    "is_binary": is_binary,
                    "internal_label": internal_label,
                    "slider": slider,
                    "experimental_widget": experimental_widget,
                    "raw_stack": raw_stack,
                    "slider_stack": slider_stack,
                    "minimum": minimum,
                    "maximum": maximum
                }
            self.input_widgets.append(widget_data)

            if is_binary:
                input_widget.toggled.connect(self.inputs_changed)
                experimental_widget.valueChanged.connect(self.inputs_changed)
                experimental_widget.editingFinished.connect(self.inputs_changed)
                experimental_widget.valueChanged.connect(
                    lambda value, data=widget_data:
                    self.sync_slider_from_value(data, value)
                )
                slider.valueChanged.connect(
                    lambda value, data=widget_data:
                    self.slider_value_changed(data, value)
                )
                self.sync_slider_from_value(widget_data, raw_value)
            else:
                input_widget.valueChanged.connect(self.inputs_changed)
                input_widget.editingFinished.connect(self.inputs_changed)
                input_widget.valueChanged.connect(
                    lambda value, data=widget_data:
                    self.sync_slider_from_value(data, value)
                )
                slider.valueChanged.connect(
                    lambda value, data=widget_data:
                    self.slider_value_changed(data, value)
                )
                self.sync_slider_from_value(widget_data, raw_value)

        self.input_scroll = self.create_table_scroll_area(
            self.input_group,
            "forwardInputScroll",
        )
        self.content_layout.addWidget(self.input_scroll)

        self.array_group = QGroupBox(
            self.language.text("forward.array.group")
        )
        self.array_group.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.array_layout = QGridLayout(self.array_group)
        self.array_layout.setSpacing(6)
        self.array_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.array_group.setVisible(False)
        self.content_layout.addWidget(self.array_group)

        self.output_group = QGroupBox(
            self.language.text("forward.outputs.group")
        )
        self.output_group.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.output_layout = QGridLayout(self.output_group)
        self.output_layout.setVerticalSpacing(6)
        self.output_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.output_layout.addWidget(
            QLabel(self.language.text("forward.column.neuron")), 0, 0
        )
        self.output_layout.addWidget(
            QLabel(self.language.text("forward.column.raw_result")), 0, 1
        )
        self.output_layout.addWidget(
            QLabel(self.language.text("forward.column.internal_y")), 0, 2
        )
        self.output_layout.addWidget(
            QLabel(self.language.text("forward.column.scaling")), 0, 3
        )
        output_range_header = QLabel(
            self.language.text("forward.column.allowed_range")
        )
        output_range_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.output_layout.addWidget(output_range_header, 0, 4, 1, 3)
        self.output_layout.addWidget(
            self.create_quality_header(), 0, 7
        )
        for row, mapping in enumerate(self.output_columns, start=1):
            self.output_layout.setRowMinimumHeight(row, 20)
            is_binary = mapping.get("data_type") == "binary"
            minimum, maximum = (
                (0.0, 1.0)
                if is_binary
                else self.training_range(mapping["column_index"])
            )
            internal_label = QLabel("–")
            internal_label.setFont(self.fixed_font)
            raw_label = QLabel("–")
            raw_label.setFont(self.fixed_font)
            calibration_label = QLabel(
                self.format_calibration(mapping["calibration"])
            )
            state_label = BinaryStateLabel(self.language, color_settings=self.color_settings) if is_binary else None
            output_bar = AnalogOutputBar(
                self.language, minimum, maximum
            )
            if is_binary:
                display_stack = QStackedWidget()
                display_stack.setFixedHeight(18)
                display_stack.addWidget(state_label)
                display_stack.addWidget(output_bar)
                display_widget = display_stack
            else:
                display_stack = None
                display_widget = output_bar
            quality_led = QLabel()
            quality_led.setFixedSize(14, 14)
            quality_led.setToolTip(
                self.language.text("forward.quality.unavailable")
            )
            quality_led.setStyleSheet(
                "QLabel { background:#a5abb0; border:1px solid #747a80; "
                "border-radius:7px; }"
            )
            quality_led.setVisible(False)
            display_container = QWidget()
            display_container_layout = QHBoxLayout(display_container)
            display_container_layout.setContentsMargins(0, 0, 0, 0)
            display_container_layout.setSpacing(6)
            display_container_layout.addWidget(quality_led)
            display_container_layout.addWidget(display_widget, 1)
            range_labels = create_range_labels(
                format_range_value(minimum),
                format_range_value(maximum),
                self.fixed_font,
            )

            self.output_layout.addWidget(
                QLabel(mapping["neuron"].name), row, 0
            )
            self.output_layout.addWidget(raw_label, row, 1)
            self.output_layout.addWidget(internal_label, row, 2)
            self.output_layout.addWidget(calibration_label, row, 3)
            self.output_layout.addWidget(
                range_labels[0], row, 4,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            )
            self.output_layout.addWidget(
                range_labels[1], row, 5, Qt.AlignmentFlag.AlignCenter,
            )
            self.output_layout.addWidget(
                range_labels[2], row, 6,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            )
            self.output_layout.addWidget(display_container, row, 7)

            self.output_widgets.append(
                {
                    "mapping": mapping,
                    "internal_label": internal_label,
                    "raw_label": raw_label,
                    "display_widget": display_widget,
                    "display_stack": display_stack,
                    "state_label": state_label,
                    "output_bar": output_bar,
                    "quality_led": quality_led,
                    "is_binary": is_binary
                }
            )

        self.range_minimum_width = max(
            self.range_column_content_width(self.input_layout, 4),
            self.range_column_content_width(self.output_layout, 4),
        )
        self.range_separator_width = max(
            self.range_column_content_width(self.input_layout, 5),
            self.range_column_content_width(self.output_layout, 5),
        )
        self.range_maximum_width = max(
            self.range_column_content_width(self.input_layout, 6),
            self.range_column_content_width(self.output_layout, 6),
        )
        self.apply_shared_column_layout(self.input_layout)
        self.apply_shared_column_layout(self.output_layout)

        self.output_scroll = self.create_table_scroll_area(
            self.output_group,
            "forwardOutputScroll",
        )
        self.content_layout.addWidget(self.output_scroll)
        self.characteristic_group = QGroupBox(self.language.text("training.metric.characteristic"))
        self.characteristic_group.setFixedHeight(280)
        characteristic_layout = QVBoxLayout(self.characteristic_group)
        output_row = QHBoxLayout()
        output_row.addWidget(QLabel(self.language.text("training.characteristic.output")))
        self.characteristic_output = QComboBox()
        for index, mapping in enumerate(self.output_columns):
            if mapping.get("data_type") != "binary":
                self.characteristic_output.addItem(self.characteristic_name(mapping), index)
        output_row.addWidget(self.characteristic_output, 1)
        characteristic_layout.addLayout(output_row)
        translate = lambda de, en: de if self.language.current_language.lower().startswith("de") else en
        self.characteristic_plot = CurvePlot(translate, {}, self.characteristic_group)
        characteristic_layout.addWidget(self.characteristic_plot, 1)
        self.characteristic_plot.input_value_requested.connect(self.characteristic_input_changed)
        self.characteristic_output.currentIndexChanged.connect(self.refresh_characteristic)
        self._characteristic_curve_key = None
        self.characteristic_group.hide()
        self.content_layout.addWidget(self.characteristic_group)
        self.main_layout.addWidget(self.content_widget)

        self.status_label = QLabel(
            self.language.text("forward.status.not_calculated")
        )
        self.status_label.setWordWrap(True)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed
        )
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.addWidget(self.status_label, 1)
        self.window_info_button = QPushButton("i", self)
        self.window_info_button.setFixedSize(26, 24)
        self.window_info_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.window_info_button.setAutoDefault(False)
        self.window_info_button.setDefault(False)
        self.window_info_button.clicked.connect(self.show_window_information)
        status_layout.addWidget(self.window_info_button)
        self.main_layout.addLayout(status_layout)

        self.experimental_info = QLabel(
            self.language.text("forward.experimental.info")
        )
        self.experimental_info.setWordWrap(True)
        self.experimental_info.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed
        )
        self.experimental_info.setStyleSheet(
            "QLabel { background: #fff3cd; border: 1px solid #d6b656; "
            "border-radius: 5px; padding: 6px; }"
        )
        self.experimental_info.setVisible(False)
        self.main_layout.addWidget(self.experimental_info)

        self.bottom_layout = QHBoxLayout()
        self.description_button = QPushButton(
            self.language.text("forward.button.description")
        )
        self.test_data_button = QPushButton(
            self.language.text("forward.button.test_data")
        )
        self.description_button.clicked.connect(self.show_description)
        self.test_data_button.clicked.connect(self.show_test_results)
        self.binary_view_button = QPushButton()
        self.binary_view_button.clicked.connect(
            self.toggle_binary_view
        )
        self.binary_view_button.setVisible(self.has_binary_columns)
        self.update_binary_view_button()
        self.array_view_button = QPushButton(
            self.language.text("forward.button.show_array")
        )
        self.array_view_button.setVisible(bool(self.array_buttons))
        self.array_view_button.clicked.connect(self.toggle_array_view)
        self.graphical_experiment_button = QPushButton(
            self.language.text("forward.button.graphical_experiment")
        )
        self.graphical_experiment_button.clicked.connect(
            self.open_graphical_experiment
        )
        self.bottom_layout.addWidget(self.description_button)
        self.bottom_layout.addWidget(self.test_data_button)
        self.bottom_layout.addWidget(self.binary_view_button)
        self.bottom_layout.addWidget(self.array_view_button)
        self.bottom_layout.addWidget(self.graphical_experiment_button)
        if author_html_export is not None:
            self.save_html_button = QPushButton(self.language.text("data.editor.save_html"))
            self.save_html_button.setAutoDefault(False)
            self.save_html_button.clicked.connect(self.save_as_html)
            self.bottom_layout.addWidget(self.save_html_button)
        self.characteristic_button = QPushButton(self.language.text("training.metric.characteristic"))
        self.characteristic_button.setCheckable(True)
        self.characteristic_button.setAutoDefault(False)
        self.characteristic_button.setVisible(self.characteristic_available())
        self.characteristic_button.toggled.connect(self.toggle_characteristic)
        self.bottom_layout.addWidget(self.characteristic_button)
        self.bottom_layout.addStretch(1)

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close
        )
        self.button_box.button(
            QDialogButtonBox.StandardButton.Close
        ).setText(self.language.text("common.close"))
        self.button_box.button(
            QDialogButtonBox.StandardButton.Close
        ).setAutoDefault(False)
        self.button_box.button(
            QDialogButtonBox.StandardButton.Close
        ).setDefault(False)
        self.button_box.rejected.connect(self.reject)
        self.bottom_layout.addWidget(self.button_box)
        self.main_layout.addLayout(self.bottom_layout)

        self.quality_reference = None
        self.rebuild_array_group()
        if self.array_buttons:
            self.toggle_array_view()
        self.update_input_previews()
        self.calculate()
        self.schedule_fit_window()

    def save_as_html(self):
        if author_html_export is None:
            return
        text = self.language.text
        try:
            directory = ""
            name = ""
            if self.project_file_path:
                directory = self.project_file_path.resolve().parent / "exporte"
                directory.mkdir(exist_ok=True)
                name = self.project_file_path.stem
            elif self.file_path:
                source = Path(self.file_path)
                directory = source.resolve().parent
                name = source.stem

            suffix = text("forward.html.file_suffix")
            filename = f"{name}_{suffix}.htm" if name else f"{suffix}.htm"
            file_path = author_html_export.choose_html_path(
                self, text("data.editor.save_html"), directory,
                text("forward.html.filter"), filename,
            )
            if file_path:
                author_html_export.write_html_file(file_path, self.as_html())
                author_html_export.offer_open_html(self, text, file_path)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, text("data.message.save_error_title"), str(error))

    def as_html(self):
        if author_html_export is None:
            return None
        validation = self.network.validate_network()
        if not validation["valid"]:
            raise ValueError("\n".join(validation["errors"]))

        slots, nodes = author_html_export.network_snapshot(self.network)
        text = self.language.text
        input_columns = ("neuron", "raw_value", "internal_x", "scaling", "allowed_range", "slider")
        output_columns = ("neuron", "raw_result", "internal_y", "scaling", "allowed_range", "display")

        def column_data(mapping, minimum, maximum):
            neuron = mapping["neuron"]
            calibration = TrainingDataIO.normalize_calibration(mapping["calibration"])
            return {
                "name": neuron.name,
                "slot": slots[neuron.id],
                "unit": str(mapping.get("unit", "")).strip(),
                "calibration": calibration,
                "scaling": self.format_calibration(calibration),
                "minimum": minimum,
                "maximum": maximum,
                "minimumText": format_range_value(minimum),
                "maximumText": format_range_value(maximum),
            }

        inputs = []
        for row in self.input_widgets:
            entry = column_data(row["mapping"], row["minimum"], row["maximum"])
            widget = row["input_widget"]
            entry.update(binary=row["is_binary"], value=self.input_value(row))
            if not row["is_binary"]:
                entry.update(step=widget.singleStep(),
                             grid=author_html_export.web_input_grid(getattr(widget, "_input_grid", None)))
            inputs.append(entry)

        outputs = []
        for row in self.output_widgets:
            bar = row["output_bar"]
            entry = column_data(row["mapping"], bar.raw_minimum, bar.raw_maximum)
            entry["binary"] = row["is_binary"] and not self.experimental_binary_mode
            outputs.append(entry)

        german = self.language.current_language == "de"
        model = {
            "projectName": self.project_file_path.stem if self.project_file_path else "",
            "nodes": nodes,
            "inputs": inputs,
            "outputs": outputs,
            "inputHeaders": [text(f"forward.column.{column}") for column in input_columns],
            "outputHeaders": [text(f"forward.column.{column}") for column in output_columns],
            "binaryColors": {
                "on": binary_presentation_colors(self.color_settings, True),
                "off": binary_presentation_colors(self.color_settings, False),
            },
            "uncertainty": self.uncertainty_settings,
            "uncertainStyle": warning_style(self.color_settings),
            "text": {
                "on": text("binary.on"),
                "off": text("binary.off"),
                "uncertain": text("forward.html.uncertain"),
                "increase": text("forward.html.increase"),
                "decrease": text("forward.html.decrease"),
                "uncertaintyHint": warning_text(self.uncertainty_settings, german),
                "invalid": text("forward.value.invalid"),
                "within": text("forward.output.within_range"),
                "outside": text("forward.output.outside_range"),
                "error": text("forward.html.calculation_error"),
            },
        }
        if self.array_buttons:
            binary_slots = {
                row["mapping"]["column_index"]: slots[row["mapping"]["neuron"].id]
                for row in self.input_widgets if row["is_binary"]
            }
            cells = [binary_slots.get(index) for index in self.input_array["column_indices"]]
            if any(slot is not None for slot in cells):
                model["inputArray"] = {
                    "columns": max(1, int(self.input_array["columns"])),
                    "cells": cells,
                    "title": text("forward.array.group"),
                    "showArray": text("forward.button.show_array"),
                    "showList": text("forward.button.show_list"),
                    "showInitially": self.array_view_active,
                    "clear": text("forward.button.clear_array"),
                    "onColor": self.color_settings.get("binary_array_on", "#242424"),
                    "offColor": self.color_settings.get("binary_array_off", "#ffffff"),
                }
        characteristic = self.html_characteristic()
        if characteristic is not None:
            model["characteristic"] = characteristic
        return author_html_export.render_forward_html(self.language, model)

    def html_characteristic(self):
        if not self.characteristic_available():
            return None

        x = self.input_columns[0]
        x_id = x["neuron"].id
        row = self.input_widgets[0]
        bounds = (row["minimum"], row["maximum"])
        if not 0 < bounds[1] - bounds[0] < math.inf:
            return None
        try:
            _, _, x_ticks = nice_ticks(*bounds, 9)
        except (ArithmeticError, ValueError):
            return None

        specification = GraphicalExperimentDialog.create_forward_specification(self)
        inputs = [dict(id=x_id, calibration=x["calibration"])]
        raw = self.current_input_values()
        curves = []
        for index, y in enumerate(self.output_columns):
            if y.get("data_type") == "binary":
                continue
            try:
                points, _ = sample_slice(
                    calculate_forward_snapshot, specification, inputs,
                    dict(id=y["neuron"].id, calibration=y["calibration"]),
                    raw, x_id, bounds, False, Event(),
                )
                if not all(math.isfinite(value) for point in points for value in point):
                    continue
                targets = self.characteristic_targets(x, y)
                ys = [value for _, value in points] + [value for _, value, _ in targets]
                low, high = min(ys), max(ys)
                pad = max((high - low) * .05, abs(high) * .01, 1e-9)
                if not math.isfinite(high - low + 2 * pad):
                    continue
                y_min, y_max, y_ticks = nice_ticks(low - pad, high + pad, 4, expand=True)
                if not math.isfinite(y_max - y_min) or y_max <= y_min:
                    continue
                curves.append({
                    "output": index,
                    "name": self.characteristic_name(y),
                    "axis": self.characteristic_axis(y),
                    "points": points,
                    "targets": [(tx, ty) for tx, ty, _ in targets if bounds[0] <= tx <= bounds[1]],
                    "yBounds": [y_min, y_max],
                    "yTicks": y_ticks,
                })
            except (ArithmeticError, KeyError, IndexError, TypeError, ValueError):
                continue

        if not curves:
            return None

        german = self.language.current_language.lower().startswith("de")
        return {
            "title": self.language.text("training.metric.characteristic"),
            "outputLabel": self.language.text("training.characteristic.output"),
            "trainingPoints": "Trainingspunkte anzeigen" if german else "Show training points",
            "actual": "Istwert" if german else "Actual",
            "targets": "Passende Sollwerte" if german else "Matching targets",
            "inputLabel": "Eingangswert" if german else "Input value",
            "xAxis": self.characteristic_axis(x),
            "xBounds": bounds,
            "xTicks": x_ticks,
            "selectedOutput": self.characteristic_output.currentData(),
            "colors": COLORS,
            "curves": curves,
        }

    @staticmethod
    def characteristic_name(mapping):
        return str(mapping.get("name") or mapping.get("column_name") or mapping["neuron"].name)

    @classmethod
    def characteristic_axis(cls, mapping):
        name = cls.characteristic_name(mapping)
        unit = str(mapping.get("unit") or "").strip()
        return f"{name} [{unit}]" if unit else name

    def characteristic_targets(self, x, y):
        targets = []
        for number, record in enumerate(self.records, 1):
            try:
                tx, ty = float(record[x["column_index"]]), float(record[y["column_index"]])
                if math.isfinite(tx) and math.isfinite(ty):
                    targets.append((tx, ty, number))
            except (IndexError, KeyError, TypeError, ValueError, OverflowError):
                continue
        return targets

    def characteristic_available(self):
        if (len(self.input_columns) != 1 or len(self.network.get_input_neurons()) != 1
                or self.input_columns[0].get("data_type") == "binary"
                or not any(m.get("data_type") != "binary" for m in self.output_columns)
                or not self.records):
            return False
        low, high = self.training_range(self.input_columns[0]["column_index"])
        return math.isfinite(low) and math.isfinite(high) and 0 < high-low < math.inf

    def toggle_characteristic(self, visible):
        visible = bool(visible and self.characteristic_available())
        self.characteristic_group.setVisible(visible)
        if visible:
            self.refresh_characteristic()
        self.schedule_fit_window()

    def characteristic_input_changed(self, value):
        if not self.characteristic_group.isHidden() and self.characteristic_available():
            self.input_widgets[0]["input_widget"].setValue(value)

    def refresh_characteristic(self, *_):
        if self.characteristic_group.isHidden() or not self.characteristic_available():
            return
        plot = self.characteristic_plot
        try:
            x = self.input_columns[0]
            y = self.output_columns[self.characteristic_output.currentData()]
            data = self.input_widgets[0]
            raw = self.current_input_values()
            bounds = (data["minimum"], data["maximum"])
            spec = GraphicalExperimentDialog.create_forward_specification(self)
            key = (spec, y["neuron"].id, repr(x["calibration"]), repr(y["calibration"]), bounds)
            if key != self._characteristic_curve_key:
                result = sample_slice(calculate_forward_snapshot, spec,
                    [dict(id=x["neuron"].id, calibration=x["calibration"])],
                    dict(id=y["neuron"].id, calibration=y["calibration"]),
                    raw, x["neuron"].id, bounds, False, Event())
                plot.points = result[0]
                self._characteristic_curve_key = key
            plot.input_name = self.characteristic_name(x)
            plot.input_unit = str(x.get("unit") or "").strip()
            plot.output_unit = str(y.get("unit") or "").strip()
            plot.x_label = self.characteristic_axis(x)
            plot.y_label = self.characteristic_axis(y)
            plot.set_targets(self.characteristic_targets(x, y))
            actual = TrainingDataIO.unscale_value(y["neuron"].output_value, y["calibration"], self.language.text)
            editor = next(data["input_widget"] for data in self.input_widgets if data["mapping"] is x)
            plot.configure_input_slider(bounds, raw[x["neuron"].id], enabled=True,
                                        grid=getattr(editor, "_input_grid", None))
            plot.set_point((raw[x["neuron"].id], actual))
            plot.note = ""
            plot.update()
        except (ArithmeticError, KeyError, IndexError, TypeError, ValueError):
            plot.points = []
            plot.set_point(None)
            plot.note = self.language.text("analysis.characteristic.no_data")
            plot.update()

    def show_window_information(self):
        """Erläutert Bedienung und Anzeigen des Erprobungsfensters."""

        show_yellow_information_dialog(
            self,
            self.language.text("forward.information.title"),
            self.language.text("forward.information.text"),
            self.language.text("common.close"),
        )

    def create_quality_header(self):
        """Ergänzt die bestehende Anzeigespalte um die LED-Erklärung."""

        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(QLabel(self.language.text("forward.column.display")))
        self.binary_led_info_button = QPushButton("i")
        self.binary_led_info_button.setFixedSize(20, 20)
        self.binary_led_info_button.setVisible(False)
        self.binary_led_info_button.clicked.connect(self.show_quality_information)
        layout.addWidget(self.binary_led_info_button)
        layout.addStretch(1)
        return widget

    def show_quality_information(self):
        german = str(getattr(self.language, "current_language", "de")).lower().startswith("de")
        show_yellow_information_dialog(
            self,
            "LED bei binären Ausgängen" if german else "LED for binary outputs",
            (
                "Die LED wird nur in der Zwischenwertansicht angezeigt.\n\n"
                "Rot: Der Ausgang wird als 0 (Aus) interpretiert.\n"
                "Grün: Der Ausgang wird als 1 (Ein) interpretiert.\n"
                "Die Umschaltung erfolgt bei einem internen Wert von 0,5.\n\n"
                "Die LED bewertet nicht, ob das Ergebnis richtig oder falsch ist."
                if german else
                "The LED is shown only in the intermediate-value view.\n\n"
                "Red: The output is interpreted as 0 (Off).\n"
                "Green: The output is interpreted as 1 (On).\n"
                "The threshold is an internal value of 0.5.\n\n"
                "The LED does not indicate whether the result is correct or incorrect."
            ),
            self.language.text("common.close"),
        )

    def build_quality_reference(self):
        """Bereitet normierte Trainingspunkte für die LED-Einordnung vor."""

        if len(self.records) < 3 or not self.input_columns:
            return None
        try:
            ranges = []
            for mapping in self.input_columns:
                values = [
                    float(record[mapping["column_index"]])
                    for record in self.records
                ]
                ranges.append((min(values), max(values)))
            vectors = []
            for record in self.records:
                vector = []
                for mapping, (minimum, maximum) in zip(
                    self.input_columns, ranges
                ):
                    value = float(record[mapping["column_index"]])
                    span = maximum - minimum
                    vector.append(
                        (value - minimum) / span if span > 1e-12 else 0.0
                    )
                vectors.append(vector)
        except (IndexError, KeyError, TypeError, ValueError):
            return None

        nearest_spacings = []
        for index, vector in enumerate(vectors):
            distances = [
                math.sqrt(
                    sum((left - right) ** 2 for left, right in zip(vector, other))
                    / max(1, len(vector))
                )
                for other_index, other in enumerate(vectors)
                if other_index != index
            ]
            positive = [distance for distance in distances if distance > 1e-12]
            if positive:
                nearest_spacings.append(min(positive))
        nearest_spacings.sort()
        typical_spacing = (
            nearest_spacings[len(nearest_spacings) // 2]
            if nearest_spacings else 0.05
        )
        return {
            "ranges": ranges,
            "vectors": vectors,
            "typical_spacing": max(0.02, typical_spacing),
        }

    def current_quality_context(self):
        reference = self.quality_reference
        if reference is None:
            return None
        try:
            current_vector = []
            for widget_data, (minimum, maximum) in zip(
                self.input_widgets, reference["ranges"]
            ):
                value = float(self.input_value(widget_data))
                span = maximum - minimum
                current_vector.append(
                    (value - minimum) / span if span > 1e-12 else 0.0
                )
            distances = []
            for index, vector in enumerate(reference["vectors"]):
                distance = math.sqrt(
                    sum(
                        (left - right) ** 2
                        for left, right in zip(current_vector, vector)
                    ) / max(1, len(vector))
                )
                distances.append((distance, index))
            distances.sort()
            return distances
        except (TypeError, ValueError):
            return None

    def update_output_quality(self, widget_data, raw_value, distances):
        """Bewertet die Datenstützung eines einzelnen Outputs kompakt."""

        led = widget_data["quality_led"]
        state = "gray"
        record_number = "–"
        if distances and self.quality_reference is not None:
            mapping = widget_data["mapping"]
            try:
                output_values = [
                    float(record[mapping["column_index"]])
                    for record in self.records
                ]
                nearest_distance, nearest_index = distances[0]
                record_number = str(nearest_index + 1)
                neighbors = distances[:min(5, len(distances))]
                if nearest_distance <= 1e-12:
                    exact = [item for item in neighbors if item[0] <= 1e-12]
                    weights = [(1.0, index) for _distance, index in exact]
                else:
                    weights = [
                        (1.0 / (distance + 0.02), index)
                        for distance, index in neighbors
                    ]
                weight_sum = sum(weight for weight, _index in weights)
                local_value = sum(
                    weight * output_values[index]
                    for weight, index in weights
                ) / max(1e-12, weight_sum)
                local_values = [output_values[index] for _weight, index in weights]
                output_minimum = min(output_values)
                output_maximum = max(output_values)
                output_span = output_maximum - output_minimum
                output_scale = max(
                    output_span,
                    max(abs(output_minimum), abs(output_maximum), 1.0) * 0.1,
                )
                local_spread = (
                    max(local_values) - min(local_values)
                ) / output_scale
                agreement = abs(float(raw_value) - local_value) / output_scale
                typical = self.quality_reference["typical_spacing"]
                green_distance = max(0.08, typical * 1.5)
                yellow_distance = max(0.25, typical * 3.0)
                within_known_range = (
                    output_minimum - output_scale * 0.1
                    <= float(raw_value)
                    <= output_maximum + output_scale * 0.1
                )
                if (
                    nearest_distance <= green_distance
                    and agreement <= max(0.12, local_spread * 1.5)
                    and within_known_range
                ):
                    state = "green"
                elif (
                    nearest_distance <= yellow_distance
                    and agreement <= max(0.30, local_spread * 2.5 + 0.05)
                    and within_known_range
                ):
                    state = "yellow"
                else:
                    state = "red"
            except (IndexError, KeyError, TypeError, ValueError):
                state = "gray"

        colors = {
            "green": ("#00c853", "#008c3a"),
            "yellow": ("#ffd600", "#b39600"),
            "red": ("#ff1744", "#b21030"),
            "gray": ("#a5abb0", "#747a80"),
        }
        background, border = colors[state]
        led.setStyleSheet(
            "QLabel { "
            f"background:{background}; border:1px solid {border}; "
            "border-radius:7px; }"
        )
        led.setToolTip(
            self.language.text(
                f"forward.quality.{state}",
                record=record_number,
            )
        )

    def update_calibration_source_label(self):
        """Kürzt einen langen Datenpfad mittig auf die sichtbare Breite."""

        if self.calibration_source_label is None:
            return

        full_text = self.language.text(
            "forward.calibration_source",
            file_path=self.file_path
        )
        available_width = max(200, self.width() - 36)
        self.calibration_source_label.setText(
            self.calibration_source_label.fontMetrics().elidedText(
                full_text,
                Qt.TextElideMode.ElideMiddle,
                available_width
            )
        )

    def update_compact_text_heights(self):
        """Begrenzt Hinweiszeilen auf ihre bei aktueller Breite nötige Höhe."""

        available_width = max(200, self.width() - 24)
        for label in (
            getattr(self, "info_label", None),
            getattr(self, "status_label", None),
            getattr(self, "experimental_info", None),
        ):
            if label is None or not label.isVisible():
                continue
            margins = label.contentsMargins()
            text_width = max(
                1,
                available_width - margins.left() - margins.right()
            )
            required_height = label.fontMetrics().boundingRect(
                0,
                0,
                text_width,
                10000,
                Qt.TextFlag.TextWordWrap,
                label.text()
            ).height() + margins.top() + margins.bottom()
            if label is getattr(self, "experimental_info", None):
                required_height += 14
            label.setFixedHeight(
                max(label.fontMetrics().height(), required_height)
            )

        calibration_label = getattr(
            self,
            "calibration_source_label",
            None
        )
        if calibration_label is not None:
            calibration_label.setFixedHeight(
                calibration_label.sizeHint().height()
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_calibration_source_label()
        self.update_compact_text_heights()

    def done(self, result):
        """Beendet den Dialog und räumt eine aktive Rastereingabe auf."""

        controller = getattr(self, "array_paint_controller", None)
        if controller is not None:
            controller.deactivate()
        super().done(result)

    def rebuild_array_group(self):
        """Baut die Rasterfelder aus der aktuellen Definition neu auf."""

        while self.array_layout.count():
            item = self.array_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.array_buttons = {}
        self.array_clear_button = None
        if not hasattr(self, "array_paint_controller"):
            self.array_paint_controller = BinaryArrayPaintController(self)
        if self.input_array is not None:
            columns = int(self.input_array.get("columns", 0))
            mappings_by_column = {
                mapping["column_index"]: mapping
                for mapping in self.input_columns
            }
            widgets_by_column = {
                data["mapping"]["column_index"]: data
                for data in self.input_widgets
            }
            for position, column_index in enumerate(
                self.input_array.get("column_indices", [])
            ):
                mapping = mappings_by_column.get(column_index)
                widget_data = widgets_by_column.get(column_index)
                if mapping is None or widget_data is None:
                    continue
                button = QPushButton()
                button.setCheckable(True)
                button.setFixedSize(58, 58)
                button.setToolTip(mapping["neuron"].name)
                button.toggled.connect(
                    lambda checked, data=widget_data:
                    self.array_cell_toggled(data, checked)
                )
                self.array_layout.addWidget(
                    button, position // max(1, columns), position % max(1, columns)
                )
                self.array_buttons[column_index] = button
            if self.array_buttons:
                self.array_clear_button = QPushButton(
                    self.language.text("forward.button.clear_array")
                )
                self.array_clear_button.setAutoDefault(False)
                self.array_clear_button.clicked.connect(self.clear_array)
                self.array_layout.addWidget(
                    self.array_clear_button,
                    (len(self.array_buttons) + max(1, columns) - 1) // max(1, columns),
                    0, 1, max(1, columns),
                    Qt.AlignmentFlag.AlignRight,
                )
        self.array_paint_controller.set_buttons(self.array_buttons.values())
        self.array_view_button.setVisible(bool(self.array_buttons))
        if not self.array_buttons:
            self.array_view_active = False
            self.array_group.setVisible(False)
            self.input_scroll.setVisible(True)
            self.input_group.setVisible(True)
        self.update_array_buttons()

    def clear_array(self):
        """Setzt nur die Eingabematrix zurück und berechnet das Netz einmal neu."""

        for data in self.input_widgets:
            if data["mapping"]["column_index"] not in self.array_buttons:
                continue
            widget = data["input_widget"]
            intermediate = data["experimental_widget"]
            with QSignalBlocker(widget), QSignalBlocker(intermediate):
                widget.setChecked(False)
                widget.update_presentation(False)
                intermediate.setValue(0.0)
                self.sync_slider_from_value(data, 0.0)
        self.inputs_changed()

    def style_array_button(self, button, checked):
        button.setText("")
        button.setStyleSheet(
            "QPushButton { border: 1px solid #8c969f; border-radius: 5px; "
            f"background: {self.color_settings.get('binary_array_on', '#242424') if checked else self.color_settings.get('binary_array_off', '#ffffff')}; "
            f"color: {self.color_settings.get('binary_array_off', '#ffffff') if checked else self.color_settings.get('binary_array_on', '#242424')}; "
            "font-size: 18px; } QPushButton:hover { border: 2px solid #4f788f; }"
        )

    def array_cell_toggled(self, widget_data, checked):
        """Überträgt einen Rasterklick auf den vorhandenen Binärschalter."""

        widget = widget_data["input_widget"]
        checked = bool(checked)

        if self.experimental_binary_mode:
            # Das Raster bleibt auch in der Zwischenwertansicht eine binäre
            # Eingabe. Deshalb müssen dort sowohl der unsichtbare
            # Ein/Aus-Schalter als auch das aktive Zwischenwertfeld folgen.
            widget.blockSignals(True)
            widget.setChecked(checked)
            widget.blockSignals(False)
            widget_data["experimental_widget"].setValue(
                1.0 if checked else 0.0
            )
        elif widget.isChecked() != checked:
            widget.setChecked(checked)

        button = self.array_buttons.get(widget_data["mapping"]["column_index"])
        if button is not None:
            self.style_array_button(button, checked)

    def update_array_buttons(self):
        for widget_data in self.input_widgets:
            column_index = widget_data["mapping"]["column_index"]
            button = self.array_buttons.get(column_index)
            if button is None:
                continue
            checked = widget_data["input_widget"].isChecked()
            button.blockSignals(True)
            button.setChecked(checked)
            button.blockSignals(False)
            self.style_array_button(button, checked)

    def toggle_array_view(self):
        """Wechselt zwischen tabellarischer Eingabe und 2D-Raster."""

        self.array_view_active = not self.array_view_active
        self.input_scroll.setVisible(not self.array_view_active)
        self.input_group.setVisible(not self.array_view_active)
        self.array_group.setVisible(self.array_view_active)
        self.array_view_button.setText(
            self.language.text(
                "forward.button.show_list"
                if self.array_view_active
                else "forward.button.show_array"
            )
        )
        self.update_array_buttons()
        self.input_layout.invalidate()
        self.input_group.adjustSize()
        self.main_layout.activate()
        self.schedule_fit_window()

    def schedule_fit_window(self):
        """Passt die normale Fensterhöhe nach einem Ansichtswechsel an."""

        QTimer.singleShot(0, self.fit_window_to_content)

    def fit_window_to_content(self):
        if self.isMaximized() or self.isFullScreen():
            return
        # Release the previous content height while an optional view change
        # is measured. The final height is fixed again below; the width stays
        # freely resizable.
        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
        self.update_compact_text_heights()
        self.main_layout.activate()
        for _pass in range(4):
            self.compact_visible_grid_groups()
            self.limit_table_scroll_heights()
            self.content_layout.activate()
            self.main_layout.activate()

        screen = QApplication.screenAt(self.frameGeometry().center())
        if screen is None:
            screen = QApplication.primaryScreen()

        requested_width = self.width()
        if self.initial_width_pending:
            requested_width = self.minimum_table_content_width()
            self.initial_width_pending = False
            if requested_width != self.width():
                self.resize(requested_width, self.height())
                self.update_compact_text_heights()
                self.content_layout.activate()
                self.main_layout.activate()

        content_height = self.content_layout.sizeHint().height()
        chrome_height = max(
            0,
            self.sizeHint().height() - self.content_widget.sizeHint().height(),
        )
        requested_height = max(self.minimumSizeHint().height(), chrome_height + content_height)
        if screen is not None:
            requested_height = min(
                requested_height,
                max(1, screen.availableGeometry().height() - 60),
            )
        self.resize(requested_width, requested_height)
        self.setFixedHeight(requested_height)

    def minimum_table_content_width(self):
        """Ermittelt die kleinste Startbreite ohne horizontales Scrollen."""

        table_width = max(
            self.input_group.minimumSizeHint().width(),
            self.output_group.minimumSizeHint().width(),
        )
        scroll_chrome = max(
            scroll.frameWidth() * 2
            + scroll.verticalScrollBar().sizeHint().width()
            for scroll in (self.input_scroll, self.output_scroll)
        )
        margins = self.main_layout.contentsMargins()
        return max(
            self.INITIAL_WIDTH,
            self.minimumSizeHint().width(),
            table_width + scroll_chrome + margins.left() + margins.right(),
        )

    def compact_visible_grid_groups(self):
        """Beendet Tabellen-Gruppen direkt nach ihrer letzten sichtbaren Zeile."""

        for group, layout in (
            (self.input_group, self.input_layout),
            (self.output_group, self.output_layout),
        ):
            if not group.isVisible():
                continue
            layout.activate()
            visible_rows = []
            for row in range(layout.rowCount()):
                widgets = [
                    item.widget()
                    for column in range(layout.columnCount())
                    for item in (layout.itemAtPosition(row, column),)
                    if (
                        item is not None
                        and item.widget() is not None
                        and item.widget().isVisible()
                    )
                ]
                if widgets:
                    visible_rows.append((row, widgets))

            if not visible_rows:
                continue

            first_widgets = visible_rows[0][1]
            content_top = min(
                widget.geometry().top()
                for widget in first_widgets
            )
            row_heights = []
            for row, widgets in visible_rows:
                row_heights.append(
                    max(
                        layout.rowMinimumHeight(row),
                        *(
                            max(
                                widget.minimumHeight(),
                                widget.sizeHint().height()
                            )
                            for widget in widgets
                        )
                    )
                )

            desired_height = (
                content_top
                + sum(row_heights)
                + layout.verticalSpacing() * (len(row_heights) - 1)
                + layout.contentsMargins().bottom()
                + 1
            )
            group.setFixedHeight(
                desired_height
            )
            layout.invalidate()
            layout.setGeometry(group.contentsRect())
            final_widgets = [
                widget
                for _row, widgets in visible_rows
                for widget in widgets
            ]
            bottom_clearance = 4 if group is self.output_group else 1
            group.setFixedHeight(
                max(widget.geometry().bottom() for widget in final_widgets)
                + layout.contentsMargins().bottom()
                + bottom_clearance
            )

    def create_table_scroll_area(self, group, object_name):
        """Kapselt eine Wertetabelle in einen eigenen Scrollbereich."""

        scroll = QScrollArea(self.content_widget)
        scroll.setObjectName(object_name)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        scroll.setWidget(group)
        return scroll

    def limit_table_scroll_heights(self):
        """Zeigt je Tabelle höchstens zwölf Datenzeilen ohne Größenverlust."""

        for scroll, group, layout in (
            (self.input_scroll, self.input_group, self.input_layout),
            (self.output_scroll, self.output_group, self.output_layout),
        ):
            if scroll.isHidden() or group.isHidden():
                continue

            layout.activate()
            visible_rows = []
            for row in range(layout.rowCount()):
                widgets = [
                    item.widget()
                    for column in range(layout.columnCount())
                    for item in (layout.itemAtPosition(row, column),)
                    if (
                        item is not None
                        and item.widget() is not None
                        and not item.widget().isHidden()
                    )
                ]
                if widgets:
                    visible_rows.append((row, widgets))

            if not visible_rows:
                continue

            # Die erste Zeile enthält die Spaltenüberschriften. Bis zu zwölf
            # Datensätze werden vollständig und ausdrücklich ohne vertikalen
            # Scrollbalken gezeigt. Ab dem 13. Datensatz ist der eigene
            # Scrollbalken der jeweiligen Tabelle immer sichtbar. Damit hängt
            # die Entscheidung nicht von Rundungsdifferenzen der Qt-Geometrie
            # ab.
            data_row_count = max(0, len(visible_rows) - 1)
            visible_limit = (self.LIST_VISIBLE_DATA_ROWS // 2
                             if not self.characteristic_group.isHidden() else self.LIST_VISIBLE_DATA_ROWS)
            if data_row_count <= visible_limit:
                scroll.setVerticalScrollBarPolicy(
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                )
                shown_rows = visible_rows
            else:
                scroll.setVerticalScrollBarPolicy(
                    Qt.ScrollBarPolicy.ScrollBarAlwaysOn
                )
                shown_rows = visible_rows[:visible_limit + 1]
            shown_bottom = max(
                widget.geometry().bottom()
                for _row, widgets in shown_rows
                for widget in widgets
            )
            viewport_height = (
                shown_bottom
                + layout.contentsMargins().bottom()
                + 2
            )
            full_height = group.height()
            scroll.setFixedHeight(
                min(full_height, viewport_height) + scroll.frameWidth() * 2
            )

    @staticmethod
    def range_column_content_width(layout, column):
        """Ermittelt die kleinste gemeinsame Breite aus den angezeigten Werten."""
        widths = []
        for row in range(1, layout.rowCount()):
            item = layout.itemAtPosition(row, column)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widths.append(widget.sizeHint().width())
        return max(widths, default=1)

    def apply_shared_column_layout(self, layout):
        """Verwendet in Ein- und Ausgabe dasselbe horizontale Spaltenraster."""

        for column, width in enumerate(self.SHARED_COLUMN_WIDTHS):
            layout.setColumnMinimumWidth(column, width)
            layout.setColumnStretch(column, 0)
            for row in range(layout.rowCount()):
                item = layout.itemAtPosition(row, column)
                widget = item.widget() if item is not None else None
                if widget is not None:
                    widget.setFixedWidth(width)

        range_columns = (
            (4, self.range_minimum_width),
            (5, self.range_separator_width),
            (6, self.range_maximum_width),
        )
        for column, width in range_columns:
            layout.setColumnMinimumWidth(column, width)
            layout.setColumnStretch(column, 0)
            for row in range(1, layout.rowCount()):
                item = layout.itemAtPosition(row, column)
                widget = item.widget() if item is not None else None
                if widget is not None:
                    widget.setFixedWidth(width)

        layout.setColumnMinimumWidth(7, self.VALUE_COLUMN_MINIMUM)
        layout.setColumnStretch(7, 1)
        for row in range(layout.rowCount()):
            item = layout.itemAtPosition(row, 7)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setMinimumWidth(self.VALUE_COLUMN_MINIMUM)
                widget.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Fixed
                )

    def training_step(self, column_index):
        """Leitet eine sinnvolle Pfeilschrittweite aus den Trainingswerten ab."""

        values = sorted({
            float(record[column_index])
            for record in self.records
            if (
                isinstance(record, (list, tuple))
                and column_index < len(record)
                and isinstance(record[column_index], (int, float))
                and not isinstance(record[column_index], bool)
                and math.isfinite(float(record[column_index]))
            )
        })
        if values and min(values) >= 0.0 and all(value.is_integer() for value in values):
            return 1.0
        differences = [
            second - first
            for first, second in zip(values, values[1:])
            if second > first
        ]
        if differences:
            return min(differences)
        if values:
            magnitude = abs(values[0])
            return magnitude / 10.0 if magnitude > 0.0 else 0.1
        return 0.1

    def sync_slider_from_value(self, widget_data, value):
        """Hält den analogen Schieberegler mit dem Zahlenfeld synchron."""

        slider = widget_data.get("slider")
        minimum = widget_data["minimum"]
        maximum = widget_data["maximum"]
        if slider is None or maximum <= minimum:
            return
        sync_slider(slider, value, minimum, maximum)

    def slider_value_changed(self, widget_data, position):
        """Übernimmt eine Reglerbewegung sofort in die Vorwärtsrechnung."""

        slider = widget_data["slider"]
        minimum = widget_data["minimum"]
        maximum = widget_data["maximum"]
        if slider.maximum() <= 0:
            return
        value = slider_value(slider, position, minimum, maximum)
        target_widget = (
            widget_data["experimental_widget"]
            if widget_data["is_binary"]
            else widget_data["input_widget"]
        )
        target_widget.setValue(value)

    def show_description(self):
        """Zeigt die Beschreibung des aktuellen Projekts."""

        parent = self.parent()
        if parent is not None and hasattr(parent, "open_project_description_dialog"):
            parent.open_project_description_dialog()

    def open_graphical_experiment(self):
        """Öffnet das getrennte, frei gestaltbare Experimentierfenster."""

        initial_values = {
            widget_data["mapping"]["neuron"].id: self.input_value(widget_data)
            for widget_data in self.input_widgets
        }
        dialog = GraphicalExperimentDialog(
            self.network,
            self.input_columns,
            self.output_columns,
            records=self.records,
            file_path=self.file_path,
            input_array=self.input_array,
            color_settings=self.color_settings,
            initial_input_values=initial_values,
            uncertainty_settings=self.uncertainty_settings,
            language_manager=self.language,
            parent=self,
            project_file_path=self.project_file_path,
        )
        dialog.exec()
        self.apply_input_values(dialog.current_input_values())

    def show_test_results(self):
        """Öffnet die Auswertung mit den aktuellen Trainingsdaten."""

        parent = self.parent()
        if parent is not None and hasattr(parent, "test_network_with_training_data"):
            parent.test_network_with_training_data()
            self.calculate()

    def update_binary_view_button(self):
        """Beschriftet die Umschaltung passend zur nächsten Ansicht."""

        self.binary_view_button.setText(
            self.language.text(
                "forward.button.show_binary"
                if self.experimental_binary_mode
                else "forward.button.show_intermediate"
            )
        )

    def toggle_binary_view(self):
        """Wechselt nur die Anzeige binärer Ausgänge."""

        self.experimental_binary_mode = not self.experimental_binary_mode
        page = 1 if self.experimental_binary_mode else 0
        for widget_data in self.output_widgets:
            if widget_data["is_binary"]:
                widget_data["display_stack"].setCurrentIndex(page)
                widget_data["quality_led"].setVisible(
                    self.experimental_binary_mode
                )
        self.binary_led_info_button.setVisible(self.experimental_binary_mode)
        self.experimental_info.setVisible(False)
        self.update_binary_view_button()

    def training_range(self, column_index):
        """Liefert die geschlossenen Rohwertgrenzen einer Trainingsspalte."""

        values = [
            float(record[column_index])
            for record in self.records
            if (
                isinstance(record, (list, tuple))
                and column_index < len(record)
                and isinstance(record[column_index], (int, float))
                and not isinstance(record[column_index], bool)
                and math.isfinite(float(record[column_index]))
            )
        ]
        if values:
            return min(values), max(values)
        return -1.0e12, 1.0e12

    def format_calibration(self, calibration):
        calibration = TrainingDataIO.normalize_calibration(calibration)
        mode = calibration["mode"]

        if mode == "minmax_0_1":
            return "0 … 1"
        if mode == "minmax_minus1_1":
            return "−1 … +1"
        if mode == "standard":
            return self.language.text("forward.scaling.standardized")
        return self.language.text("forward.scaling.none")

    def update_input_previews(self):
        for widget_data in self.input_widgets:
            mapping = widget_data["mapping"]

            try:
                internal_value = TrainingDataIO.scale_value(
                    self.input_value(widget_data),
                    mapping["calibration"],
                    self.language.text
                )
                text = format_number(internal_value, 7)
            except (TypeError, ValueError):
                text = self.language.text("forward.value.invalid")

            widget_data["internal_label"].setText(text)
        self.update_array_buttons()

    def input_value(self, widget_data):
        widget = widget_data["input_widget"]
        return (
            widget.numeric_value()
            if widget_data["is_binary"]
            else widget.value()
        )

    def current_input_values(self):
        """Liefert die aktuellen Experimentwerte in ihren Rohwerteinheiten."""

        return {
            data["mapping"]["neuron"].id: float(self.input_value(data))
            for data in self.input_widgets
        }

    def apply_input_values(self, values):
        """Übernimmt Eingaben aus dem grafischen Experiment in dieses Fenster."""

        values = dict(values or {})
        for data in self.input_widgets:
            neuron_id = data["mapping"]["neuron"].id
            if neuron_id not in values:
                continue
            value = float(values[neuron_id])
            if data["is_binary"]:
                checked = value > 0.5
                data["input_widget"].blockSignals(True)
                data["input_widget"].setChecked(checked)
                data["input_widget"].blockSignals(False)
                data["experimental_widget"].blockSignals(True)
                data["experimental_widget"].setValue(1.0 if checked else 0.0)
                data["experimental_widget"].blockSignals(False)
                value = 1.0 if checked else 0.0
            else:
                value = max(data["minimum"], min(data["maximum"], value))
                data["input_widget"].blockSignals(True)
                data["input_widget"].setValue(value)
                data["input_widget"].blockSignals(False)
            self.sync_slider_from_value(data, value)
        self.update_input_previews()
        self.calculate()

    def inputs_changed(self, *_):
        self.update_input_previews()
        self.calculate()

    def calculate(self, *_):
        try:
            self.network.reset_runtime_values()

            for widget_data in self.input_widgets:
                mapping = widget_data["mapping"]
                neuron = mapping["neuron"]
                neuron.input_value = TrainingDataIO.scale_value(
                    self.input_value(widget_data),
                    mapping["calibration"],
                    self.language.text
                )
                neuron.set_external_input_value(
                    self.input_value(widget_data),
                    mapping["calibration"]["mode"] != "none",
                    unit=mapping.get("unit", ""),
                    is_binary=mapping.get("data_type") == "binary"
                )
                neuron.update()

            self.network.forward_pass()

            for widget_data in self.output_widgets:
                mapping = widget_data["mapping"]
                internal_value = mapping["neuron"].output_value
                raw_value = TrainingDataIO.unscale_value(
                    internal_value,
                    mapping["calibration"],
                    self.language.text
                )
                widget_data["internal_label"].setText(
                    format_number(internal_value, 4)
                )
                widget_data["raw_label"].setText(
                    (
                        f"{format_number(raw_value, 4)} {mapping['unit']}"
                        if mapping.get("unit")
                        else format_number(raw_value, 4)
                    )
                )
                if widget_data["is_binary"]:
                    uncertain = is_uncertain(internal_value, self.uncertainty_settings)
                    tooltip = warning_text(self.uncertainty_settings, self.language.current_language == "de")
                    widget_data["state_label"].set_state(
                        internal_value > 0.5, uncertain, tooltip
                    )
                    active = internal_value > 0.5
                    border, background, _ = state_palette(self.color_settings, active,
                        ("#008c3a", "#00c853", "") if active else ("#9f1612", "#d91e18", ""))
                    widget_data["quality_led"].setStyleSheet(f"background:{background}; border:1px solid {border}; border-radius:7px;")
                    for label in (widget_data["internal_label"], widget_data["raw_label"]):
                        label.setStyleSheet(warning_style(self.color_settings) if uncertain else "")
                        label.setToolTip(tooltip if uncertain else "")
                    if uncertain:
                        widget_data["quality_led"].setStyleSheet(warning_style(self.color_settings))
                    widget_data["quality_led"].setToolTip(tooltip if uncertain else "")
                widget_data["output_bar"].set_result(raw_value)
                mapping["neuron"].set_external_output_values(
                    actual_value=raw_value,
                    is_raw=mapping["calibration"]["mode"] != "none",
                    unit=mapping.get("unit", ""),
                    is_binary=mapping.get("data_type") == "binary"
                )

        except (TypeError, ValueError) as error:
            QMessageBox.warning(
                self,
                self.language.text("forward.message.title"),
                str(error)
            )
            return

        self.refresh_characteristic()
        self.calculation_performed = True
        self.status_label.setText(
            self.language.text("forward.status.completed_unchanged")
        )
        self.calculation_updated.emit()
