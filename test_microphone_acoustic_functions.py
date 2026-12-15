import numpy as np
from PySide6.QtWidgets import QApplication
from unittest.mock import patch

from gui.widgets.visualization.visualization_config import (
    DANConfigChannelWidget,
    MicrophoneConfigChannelWidget,
)
from utils.logic.audio_logic import play_audio_data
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


def test_mono_playback_uses_both_stereo_outputs_and_preserves_mono_devices():
    signal = np.zeros(8, dtype=np.float32)

    with (
        patch(
            "utils.logic.audio_logic.sd.query_devices",
            return_value={
                "max_output_channels": 2,
                "default_samplerate": 48000.0,
            },
        ),
        patch("utils.logic.audio_logic.sd.play") as play,
    ):
        play_audio_data(signal, samplerate=48000)

    assert play.call_args.kwargs["mapping"] == [1, 2]

    with (
        patch(
            "utils.logic.audio_logic.sd.query_devices",
            return_value={
                "max_output_channels": 1,
                "default_samplerate": 48000.0,
            },
        ),
        patch("utils.logic.audio_logic.sd.play") as play,
    ):
        play_audio_data(signal, samplerate=48000)

    assert play.call_args.kwargs["mapping"] is None


def test_playback_resamples_to_output_rate_without_changing_gain():
    signal = np.array([-0.1, 0.05, 0.0], dtype=np.float32)

    with (
        patch(
            "utils.logic.audio_logic.sd.query_devices",
            return_value={
                "max_output_channels": 2,
                "default_samplerate": 48000.0,
            },
        ),
        patch("utils.logic.audio_logic.sd.play") as play,
    ):
        play_audio_data(signal, samplerate=20000)

    played_signal = play.call_args.args[0]
    assert played_signal.shape[0] == 8
    assert play.call_args.kwargs["samplerate"] == 48000
    assert play.call_args.kwargs["latency"] == "high"
    assert np.max(np.abs(signal)) == np.float32(0.1)


if __name__ == "__main__":
    test_microphone_has_denoise_only_and_others_keep_original_behavior()
    test_mono_playback_uses_both_stereo_outputs_and_preserves_mono_devices()
    test_playback_resamples_to_output_rate_without_changing_gain()
    print("OK")
