from utils.enums.text_enum import AppMeasureRadioButton
from utils.enums.text_enum import AppButtonText
from utils.enums.text_enum import AppLabelText
from PySide6.QtWidgets import (
    QGroupBox,
    QVBoxLayout,
    QFormLayout,
    QCheckBox,
    QPushButton,
    QRadioButton,
    QLayout,
)
from utils.enums.text_enum import AppChannelTypeText
from utils.gui.groupbox_utils import set_groupbox_title_in_bold
from utils.gui.layout_utils import add_widgets_to_layout, add_widget_rows_to_formlayout


class MeasureConfigBoxImportationWidget(QGroupBox):
    def __init__(self):
        super().__init__(AppLabelText.MeasureConfigImportationTitle)
        set_groupbox_title_in_bold(self)
        self.main_layout = QVBoxLayout(self)

        self.importation_checkboxes: dict[AppChannelTypeText, QCheckBox] = {}

        self.checkbox_microphone = self.add_importation_checkbox(
            AppChannelTypeText.Microphone
        )
        self.checkbox_microphone.setChecked(True)

        self.checkbox_dan = self.add_importation_checkbox(AppChannelTypeText.Naf)
        self.checkbox_dab = self.add_importation_checkbox(AppChannelTypeText.Oaf)
        self.checkbox_pio = self.add_importation_checkbox(AppChannelTypeText.Iop)
        self.checkbox_egg = self.add_importation_checkbox(AppChannelTypeText.Egg)

        self.plot_data_push_button = QPushButton(AppButtonText.PlotData)

        add_widgets_to_layout(
            self.main_layout,
            [
                self.checkbox_microphone,
                self.checkbox_dan,
                self.checkbox_dab,
                self.checkbox_pio,
                self.checkbox_egg,
                self.plot_data_push_button,
            ],
        )

    def add_importation_checkbox(self, tmp_name: AppChannelTypeText):
        checkbox = QCheckBox(tmp_name)
        self.importation_checkboxes[tmp_name] = checkbox
        return checkbox


class MeasureConfigGroupBoxGraphOptionsWidget(QGroupBox):
    def __init__(self):
        super().__init__("Graph Options")
        set_groupbox_title_in_bold(self)
        self.main_layout = QVBoxLayout(self)

        self.checkbox_textgrid_mic = QCheckBox(
            f"{AppLabelText.TextGridTitle} (Microphone)"
        )
        self.checkbox_textgrid_other = QCheckBox(
            f"{AppLabelText.TextGridTitle} (Other Data)"
        )

        # Disabled by default until a TextGrid is actually received from Visualization
        self.checkbox_textgrid_mic.setDisabled(True)
        self.checkbox_textgrid_other.setDisabled(True)

        add_widgets_to_layout(
            self.main_layout,
            [self.checkbox_textgrid_mic, self.checkbox_textgrid_other],
        )


class MeasureConfigGroupBoxTransformationWidget(QGroupBox):
    def __init__(self):
        super().__init__(AppLabelText.MeasureTransformationGraphTitle)
        set_groupbox_title_in_bold(self)
        self.main_layout = QVBoxLayout(self)

        self.radio_button_no = QRadioButton(AppMeasureRadioButton.No)
        self.radio_button_no.setChecked(True)
        self.radio_button_spectrogram = QRadioButton(AppMeasureRadioButton.Spectrogram)
        self.radio_button_f0 = QRadioButton(AppMeasureRadioButton.FZero)
        self.radio_button_formants = QRadioButton(AppMeasureRadioButton.Formants)
        self.radio_button_oq = QRadioButton(AppMeasureRadioButton.Oq)

        self.process_transformation_push_button = QPushButton(AppButtonText.Process)
        self.process_transformation_push_button.setDisabled(True)
        self.process_transformation_push_button.setToolTip(
            "Microphone data must be plotted to process transformations."
        )

        add_widgets_to_layout(
            self.main_layout,
            [
                self.radio_button_no,
                self.radio_button_spectrogram,
                self.radio_button_f0,
                self.radio_button_formants,
                self.radio_button_oq,
                self.process_transformation_push_button,
            ],
        )


class MeasureConfigWidget(QGroupBox):
    def __init__(self):
        super().__init__()
        self.main_layout = QFormLayout(self)
        self.main_layout.setHorizontalSizeConstraint(
            QLayout.SizeConstraint.SetFixedSize
        )

        self.data_selection_groupbox = MeasureConfigBoxImportationWidget()
        self.microphone_transformation_groupbox = (
            MeasureConfigGroupBoxTransformationWidget()
        )
        self.graph_options_groupbox = MeasureConfigGroupBoxGraphOptionsWidget()

        add_widget_rows_to_formlayout(
            self.main_layout,
            [
                self.data_selection_groupbox,
                self.graph_options_groupbox,
                self.microphone_transformation_groupbox,
            ],
        )

        # Dynamically disable the transformation box if Mic is unchecked
        self.data_selection_groupbox.checkbox_microphone.toggled.connect(
            self.microphone_transformation_groupbox.setEnabled
        )
