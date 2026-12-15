import numpy as np
from PySide6.QtWidgets import QApplication

from gui.widgets.visualization.visualization_config import (
    DANConfigChannelWidget,
    MicrophoneConfigChannelWidget,
)
from utils.enums.text_enum import AppChannelTypeText


def test_microphone_has_denoise_only_and_others_keep_original_behavior():
    app = QApplication.instance() or QApplication([])
    mic_widget = MicrophoneConfigChannelWidget()
    dan_widget = DANConfigChannelWidget()

    assert hasattr(mic_widget, "acoustic_box")
    assert not hasattr(dan_widget, "acoustic_box")
    assert list(mic_widget.acoustic_box.checkboxes.keys()) == ["Denoise"]

    mic_widget.acoustic_box.set_active_functions(["Denoise"])
    state = mic_widget._get_current_state()

    assert state.active_functions == ["Denoise"]

    raw_signal = np.array([1.0, 2.0, 3.0, 4.0], dtype=float)
    transformed = state.apply_transform(
        raw_signal,
        rate=100,
        channel_type=AppChannelTypeText.Microphone,
    )

    assert transformed.shape == raw_signal.shape
    assert np.isfinite(transformed).all()


if __name__ == "__main__":
    test_microphone_has_denoise_only_and_others_keep_original_behavior()
    print("OK")
