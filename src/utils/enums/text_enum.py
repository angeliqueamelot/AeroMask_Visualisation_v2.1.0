"""
Enum classes have been to chosen in order to write once and for all
most of the important strings of the app which may be susceptible of
multiple use.
Yet some text may still be hardoced/logically generated in some parts the app.
If translation is needed at some  point, note that the enum values could be used as keys in a dict.
"""

from PySide6.QtWidgets import QLabel
from enum import StrEnum


class AppTextEnum(StrEnum):
    def to_bold_qlabel(self):
        """Copies the value of the enum instance
        to a QLabel anb make it bold text

        Returns:
            QLabel: with enum value as bolded text
        """
        label = QLabel(self)
        label.setStyleSheet("font-weight: bold")
        return label


class AppFileFormat(AppTextEnum):
    Mat = ".mat"
    Scl = ".scl"
    TextGrid = ".TextGrid"
    Config = ".Config"
    Wav = ".wav"

    def capitalized_form(self):
        """Removes the '.' prefix and return in upper case form"""
        return self.removeprefix(".").upper()


class AppMenuText(AppTextEnum):
    File = "File"
    Signal = "Signal"
    SaveAs = "Save As"
    Save = "Save..."
    Open = "Open"
    ExportAs = "Export As"
    Envelope = "Envelope"
    Filter = "Filter"


class AppChannelTypeText(AppTextEnum):
    Microphone = "Microphone"
    Iop = "IOP"
    Naf = "NAF"
    Oaf = "OAF"
    Egg = "EGG"


class AppActionMenuText(AppTextEnum):
    Offset = "Offset"
    MIPerSec = "MI/sec"
    Detrend = "Detrend"
    Adjust = "Adjust"
    Cursors = "Cursors"
    SaveCutMat = f"Cut Zoomed Data ({AppFileFormat.Mat})"
    SaveNewConfig = f"Workspace Config ({AppFileFormat.Config})"
    ExportAsWav = f"{AppChannelTypeText.Microphone} Channel as New {AppFileFormat.Wav}"
    One = "ONE"
    All = "ALL"


class AppTextGridTier(AppTextEnum):
    # !WARNING: Directly affects the expected tier from the TextGrid file
    graph_tier = "Phoneme"
    list_tier = "Mot"


class AppLabelText(AppTextEnum):
    ZeroLine = "ZeroLine Offset"
    Calibration = "Calibration"
    ZeroLineValue = "Zero Line Value:"
    TextGridTitle = "TextGrid"
    TextGridContentIndication = f"Tier: {AppTextGridTier.list_tier}"
    ConfigTitle = "Config"
    MeasureMicrophoneGraphTitle = "Microphone Data"
    MeasureTransformationGraphTitle = "Transformation Graph"
    MeasureOtherDataGraphTitle = "Other Data"
    MeasureConfigImportationTitle = "Visualization Data"
    TextGridNoFileLoaded = "No File Loaded"


class AppConfigChannelText(AppTextEnum):
    TextGridCheckBox = "Display"
    ChannelPreNumberCombobox = "Channel"
    TextGridPreCheckBox = "TextGrid"
    TransformationCheckbox = "Apply"


class AppMeasureRadioButton(AppTextEnum):
    No = "No"
    Spectrogram = "Spectrogram"
    FZero = "F0"
    Formants = "Formants"
    Oq = "OQ"


class AppButtonText(AppTextEnum):
    Data = "Data"
    SetZero = "Set 0"
    Ok = "OK"
    Play = "Play"
    Stop = "Stop"
    SaveTable = "Save Table"
    Adjust = "Adjust"
    ClearAdjust = "Clear Adjust"
    PlotData = "Plot Data"
    Process = "Process"


class AppToolTipText(AppTextEnum):
    ConstantCantBeChanged = "Constant: Can't be changed manually"


class AppTextGridText(AppTextEnum):
    DefaultSilence = "sil"
