from math import gcd

import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly


def play_audio_data(data: np.ndarray, samplerate: int):
    output_device = sd.query_devices(kind="output")
    output_channels = output_device["max_output_channels"]
    output_samplerate = int(output_device["default_samplerate"])
    playback_data = data

    if samplerate != output_samplerate:
        divisor = gcd(samplerate, output_samplerate)
        playback_data = resample_poly(
            data,
            output_samplerate // divisor,
            samplerate // divisor,
            axis=0,
        )

    mapping = [1, 2] if data.ndim == 1 and output_channels >= 2 else None
    sd.play(
        playback_data,
        samplerate=output_samplerate,
        mapping=mapping,
        latency="high",
    )
