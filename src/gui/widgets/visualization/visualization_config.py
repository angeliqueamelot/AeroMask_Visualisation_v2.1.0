from utils.config.user_preferences import USER_PREFS
from utils.logic.math.acoustic_math import ACOUSTIC_PIPELINE_REGISTRY
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QLayout
from utils.models.data_model import SclCalibrationDataModel
from utils.models.data_model import ChannelSavedStateModel
from utils.models.data_model import WorkspaceConfigModel
from utils.enums.text_enum import AppFileFormat
from utils.enums.text_enum import AppConfigChannelText
from utils.enums.text_enum import AppToolTipText
from utils.models.data_model import MaskSpecificChannelConfigPayload
from utils.models.data_model import BaseChannelConfigPayload
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QComboBox,
    QDoubleSpinBox,
    QCheckBox,
    QWidget,
    QAbstractSpinBox,
    QListView,
)
from utils.enums.text_enum import AppLabelText, AppChannelTypeText
from utils.gui.widget_utils import set_widgets_enabled
from utils.gui.layout_utils import (
    add_label_with_widget_rows_to_formlayout,
    add_widget_rows_to_formlayout,
)
from utils.gui.groupbox_utils import set_groupboxes_title_in_bold


class ConfigAcousticFunctionsGroupBox(QGroupBox):
    state_changed = Signal()

    def __init__(
        self,
        parent=None,
        function_names: list[str] | None = None,
        title: str = "Acoustic Functions",
    ):
        super().__init__(title, parent)
        self.main_layout = QVBoxLayout(self)
        self.checkboxes: dict[str, QCheckBox] = {}

        # Build UI dynamically from the Registry
        if function_names is None:
            function_names = [
                name
                for name in ACOUSTIC_PIPELINE_REGISTRY
                if name not in {"Denoise", "Zeroline Offset Auto"}
            ]
        for func_name in function_names:
            cb = QCheckBox(func_name)
            self.checkboxes[func_name] = cb
            self.main_layout.addWidget(cb)
            cb.checkStateChanged.connect(self._on_checkbox_toggled)

    def _on_checkbox_toggled(self, state):
        """Safely catches the checkbox integer state and emits our parameterless signal."""
        self.state_changed.emit()

    def get_active_functions(self) -> list[str]:
        """Returns a list of strings for the active checkboxes."""
        return [name for name, cb in self.checkboxes.items() if cb.isChecked()]

    def set_active_functions(self, active_list: list[str]):
        """Safely checks the boxes that match the loaded list."""
        for name, cb in self.checkboxes.items():
            cb.setChecked(name in active_list)


class ConfigChannelComboBoxWidget(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())  # Guarantees row enabling/disabling works on all OSs
        self.addItem(str(None))


class ConfigChannelWidget(QGroupBox):
    # Broadcasts the channel type and a dict of its current settings
    config_changed = Signal(object, object)

    def __init__(self, channel_name: AppChannelTypeText):
        super().__init__()
        self.channel_name = channel_name
        self.setTitle(self.channel_name)
        self.main_layout = QFormLayout(self)
        self.channel_number_combobox = ConfigChannelComboBoxWidget(self)
        self._channel_dependant_widgets: list[QWidget] = []

        self.textgrid_display_checkbox = QCheckBox(
            AppConfigChannelText.TextGridCheckBox
        )
        self.textgrid_display_checkbox.setDisabled(True)
        self.textgrid_display_checkbox.setToolTip(
            f"A {AppFileFormat.TextGrid} must be loaded beforehand."
        )

        self.channel_number_combobox.currentTextChanged.connect(self._emit_config_state)

        add_label_with_widget_rows_to_formlayout(
            self.main_layout,
            [
                (
                    AppConfigChannelText.ChannelPreNumberCombobox,
                    self.channel_number_combobox,
                ),
                (
                    AppConfigChannelText.TextGridPreCheckBox,
                    self.textgrid_display_checkbox,
                ),
            ],
        )

    def _get_current_state(self) -> BaseChannelConfigPayload:
        return BaseChannelConfigPayload(
            assigned_id=self.channel_number_combobox.currentText()
        )

    def _emit_config_state(self, *args):
        # Enable/Disable dependent widgets if a channel is assigned
        is_assigned = self.channel_number_combobox.currentIndex() > 0
        set_widgets_enabled(self._channel_dependant_widgets, is_assigned)
        self.config_changed.emit(self.channel_name, self._get_current_state())


class ConfigMaskSpecificChannelWidget(ConfigChannelWidget):
    def __init__(self, channel_name: AppChannelTypeText):
        super().__init__(channel_name)

        # Pull from Pydantic Configuration
        decimals = USER_PREFS.calibration.spinbox_decimals
        def_calib = USER_PREFS.calibration.default_calibration_value
        def_zero = USER_PREFS.calibration.default_zero_line_value
        z_min = USER_PREFS.calibration.zero_line_minimum
        z_max = USER_PREFS.calibration.zero_line_maximum

        # Calibration Initialization
        self.calibration_double_spinbox = QDoubleSpinBox()
        self.calibration_double_spinbox.setDecimals(decimals)
        self.calibration_double_spinbox.setMinimum(0.0)
        self.calibration_double_spinbox.setValue(def_calib)

        # Zero-Line Initialization
        self.zero_line_double_spinbox = QDoubleSpinBox()
        self.zero_line_double_spinbox.setDecimals(decimals)
        self.zero_line_double_spinbox.setRange(z_min, z_max)
        self.zero_line_double_spinbox.setValue(def_zero)

        # Explicitly force the step type
        self.zero_line_double_spinbox.setSingleStep(0.1)
        self.zero_line_double_spinbox.setStepType(
            QAbstractSpinBox.StepType.AdaptiveDecimalStepType
        )

        self.acoustic_box = ConfigAcousticFunctionsGroupBox(self)

        self._channel_dependant_widgets.extend(
            [
                self.calibration_double_spinbox,
                self.zero_line_double_spinbox,
                self.acoustic_box,
            ]
        )

        set_widgets_enabled(self._channel_dependant_widgets, False)

        add_label_with_widget_rows_to_formlayout(
            self.main_layout,
            [
                (AppLabelText.Calibration, self.calibration_double_spinbox),
                (AppLabelText.ZeroLine, self.zero_line_double_spinbox),
            ],
        )

        self.main_layout.addRow(self.acoustic_box)

        # Connect the signals
        self.calibration_double_spinbox.valueChanged.connect(self._emit_config_state)
        self.zero_line_double_spinbox.valueChanged.connect(self._emit_config_state)
        self.acoustic_box.state_changed.connect(self._emit_config_state)
        self.acoustic_box.state_changed.connect(self._update_zero_line_ui_state)

    def _update_zero_line_ui_state(self):
        """Disables the zero_line spinbox if Detrend is active, since Detrend erases manual offsets."""
        active_funcs = self.acoustic_box.get_active_functions()

        is_detrend_active = any(
            "detrend" in func_name.lower() for func_name in active_funcs
        )

        if is_detrend_active:
            self.zero_line_double_spinbox.setDisabled(True)
            self.zero_line_double_spinbox.setToolTip(
                "Zero-line offset is disabled because 'Detrend' automatically centers the data at 0."
            )
        else:
            self.zero_line_double_spinbox.setEnabled(True)
            self.zero_line_double_spinbox.setToolTip("")

    def _get_current_state(self) -> MaskSpecificChannelConfigPayload:
        return MaskSpecificChannelConfigPayload(
            assigned_id=self.channel_number_combobox.currentText(),
            calibration=self.calibration_double_spinbox.value(),
            zero_line=self.zero_line_double_spinbox.value(),
            active_functions=self.acoustic_box.get_active_functions(),
        )


class MicrophoneConfigChannelWidget(ConfigChannelWidget):
    def __init__(self):
        super().__init__(AppChannelTypeText.Microphone)
        self.acoustic_box = ConfigAcousticFunctionsGroupBox(
            self,
            function_names=["Denoise", "Zeroline Offset Auto"],
            title="Acoustics Functions",
        )
        self._channel_dependant_widgets.append(self.acoustic_box)
        set_widgets_enabled(self._channel_dependant_widgets, False)
        self.main_layout.addRow(self.acoustic_box)
        self.acoustic_box.state_changed.connect(self._emit_config_state)

    def _get_current_state(self) -> BaseChannelConfigPayload:
        return BaseChannelConfigPayload(
            assigned_id=self.channel_number_combobox.currentText(),
            active_functions=self.acoustic_box.get_active_functions(),
        )


class DANConfigChannelWidget(ConfigMaskSpecificChannelWidget):
    def __init__(self):
        super().__init__(AppChannelTypeText.Naf)


class DABConfigChannelWidget(ConfigMaskSpecificChannelWidget):
    def __init__(self):
        super().__init__(AppChannelTypeText.Oaf)


class PIOConfigChannelWidget(ConfigMaskSpecificChannelWidget):
    def __init__(self):
        super().__init__(AppChannelTypeText.Iop)
        pio_default = USER_PREFS.calibration.pio_default_calibration

        self.calibration_double_spinbox.setValue(pio_default)
        self.calibration_double_spinbox.setReadOnly(True)
        self.calibration_double_spinbox.setToolTip(AppToolTipText.ConstantCantBeChanged)


class EGGConfigChannelWidget(ConfigChannelWidget):
    def __init__(self):
        super().__init__(AppChannelTypeText.Egg)
        self.acoustic_box = ConfigAcousticFunctionsGroupBox(
            self,
            function_names=["Zeroline Offset Auto"],
            title="Acoustics Functions",
        )
        self._channel_dependant_widgets.append(self.acoustic_box)
        set_widgets_enabled(self._channel_dependant_widgets, False)
        self.main_layout.addRow(self.acoustic_box)
        self.acoustic_box.state_changed.connect(self._emit_config_state)

    def _get_current_state(self) -> BaseChannelConfigPayload:
        return BaseChannelConfigPayload(
            assigned_id=self.channel_number_combobox.currentText(),
            active_functions=self.acoustic_box.get_active_functions(),
        )


class VisualizationConfigWidget(QGroupBox):
    channel_config_updated = Signal(object, object)
    textgrid_display_toggled = Signal(object, bool)

    def __init__(self):
        super().__init__()
        
        # --- FIXATION DE LA LARGEUR DU PANNEAU DE GAUCHE ---
        self.setMinimumWidth(210)
        self.setMaximumWidth(240)

        self.main_layout = QFormLayout(self)
        self.title_label = AppLabelText.ConfigTitle.to_bold_qlabel()
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._channel_config_widgets: dict[AppChannelTypeText, ConfigChannelWidget] = {}
        self.add_channel_config_widget(MicrophoneConfigChannelWidget())
        self.add_channel_config_widget(DANConfigChannelWidget())
        self.add_channel_config_widget(DABConfigChannelWidget())
        self.add_channel_config_widget(PIOConfigChannelWidget())
        self.add_channel_config_widget(EGGConfigChannelWidget())

        set_groupboxes_title_in_bold(list(self._channel_config_widgets.values()))
        add_widget_rows_to_formlayout(
            self.main_layout,
            # pyrefly: ignore [bad-argument-type]
            [self.title_label] + list(self._channel_config_widgets.values()),
        )

    def add_channel_config_widget(self, widget: ConfigChannelWidget):
        self._channel_config_widgets[widget.channel_name] = widget

        # Relay the signals
        widget.config_changed.connect(self.channel_config_updated.emit)
        widget.textgrid_display_checkbox.checkStateChanged.connect(
            lambda state, name=widget.channel_name: self.textgrid_display_toggled.emit(
                name, state == Qt.CheckState.Checked
            )
        )

        widget.channel_number_combobox.currentIndexChanged.connect(
            self._update_combobox_exclusivity
        )

    def populate_available_channels(self, channel_ids: list[str]):
        """Called by the Controller when new data is loaded."""
        for widget in self._channel_config_widgets.values():
            combo = widget.channel_number_combobox
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(str(None))
            combo.addItems(channel_ids)
            combo.blockSignals(False)

        # Run exclusivity check immediately after populating
        self._update_combobox_exclusivity()

    def enable_textgrid_checkboxes(self, enabled: bool):
        for widget in self._channel_config_widgets.values():
            widget.textgrid_display_checkbox.setEnabled(enabled)

    def apply_scl_calibration(self, scl_data: SclCalibrationDataModel):
        """Locates the Oral (DAB) and Nasal (DAN) widgets and updates their calibration spins."""
        dab_widget = self._channel_config_widgets.get(AppChannelTypeText.Oaf)
        dan_widget = self._channel_config_widgets.get(AppChannelTypeText.Naf)

        if isinstance(dab_widget, ConfigMaskSpecificChannelWidget):
            dab_widget.calibration_double_spinbox.setValue(scl_data.oral_calibration)
            dab_widget.zero_line_double_spinbox.setValue(scl_data.oral_zero_line)

        if isinstance(dan_widget, ConfigMaskSpecificChannelWidget):
            dan_widget.calibration_double_spinbox.setValue(scl_data.nasal_calibration)
            dan_widget.zero_line_double_spinbox.setValue(scl_data.nasal_zero_line)

    def get_current_configuration_state(self) -> WorkspaceConfigModel:
        """Takes a strictly typed snapshot of the current channels and values."""
        channels_dict = {}

        for channel_type, widget in self._channel_config_widgets.items():
            state = ChannelSavedStateModel(
                assigned_id=widget.channel_number_combobox.currentText()
            )

            if isinstance(widget, ConfigMaskSpecificChannelWidget):
                state.calibration = widget.calibration_double_spinbox.value()
                state.zero_line = widget.zero_line_double_spinbox.value()

            if hasattr(widget, "acoustic_box"):
                state.active_functions = widget.acoustic_box.get_active_functions()

            channels_dict[channel_type.value] = state

        return WorkspaceConfigModel(channels=channels_dict)

    def apply_configuration_state(self, config_model: WorkspaceConfigModel):
        """Reads a strictly typed model and updates the UI widgets."""
        for channel_type, widget in self._channel_config_widgets.items():
            saved_state = config_model.channels.get(channel_type.value)

            if not saved_state:
                continue

            assigned_id = saved_state.assigned_id or "None"
            combo_idx = widget.channel_number_combobox.findText(assigned_id)
            if combo_idx >= 0:
                widget.channel_number_combobox.setCurrentIndex(combo_idx)

            if isinstance(widget, ConfigMaskSpecificChannelWidget):
                if (
                    saved_state.calibration is not None
                    and channel_type != AppChannelTypeText.Iop
                ):
                    widget.calibration_double_spinbox.setValue(saved_state.calibration)

                if saved_state.zero_line is not None:
                    widget.zero_line_double_spinbox.setValue(saved_state.zero_line)

            if hasattr(widget, "acoustic_box"):
                widget.acoustic_box.set_active_functions(saved_state.active_functions)

    def _update_combobox_exclusivity(self, *args):
        """Disables channel IDs in the dropdowns if they are assigned elsewhere."""
        
        # 1. Collecter tous les index actuellement sélectionnés (sauf index 0 / "None")
        selected_indexes = set()
        for widget in self._channel_config_widgets.values():
            idx = widget.channel_number_combobox.currentIndex()
            if idx > 0:
                selected_indexes.add(idx)

        # 2. Parcourir toutes les QComboBox et griser les items déjà choisis ailleurs
        for widget in self._channel_config_widgets.values():
            combo = widget.channel_number_combobox
            model = combo.model()
            current_idx = combo.currentIndex()

            combo.blockSignals(True)
            for row in range(1, combo.count()):
                item = model.item(row)
                if item:
                    # Désactiver si déjà sélectionné ailleurs, sauf si c'est la sélection du combobox courant
                    should_disable = (row in selected_indexes) and (row != current_idx)
                    item.setEnabled(not should_disable)
            combo.blockSignals(False)