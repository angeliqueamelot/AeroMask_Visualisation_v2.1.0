from utils.enums.text_enum import AppChannelTypeText
import numpy as np
from scipy.signal import butter, bessel, filtfilt, detrend, find_peaks, wiener
from scipy.interpolate import CubicSpline

# For some reasons parselmouth is no detected by pyrefly here atm
# pyrefly: ignore [missing-import]
import parselmouth


# Measure tab
def spectrogram_from_signal(
    data: np.ndarray, rate: int, max_freq: int = 8000, dynamic_range: float = 50.0
):
    """
    Computes a true Praat spectrogram using the parselmouth C++ engine.
    Returns: times, frequencies, and the 2D decibel matrix.
    """
    # Create Praat Sound object directly from the numpy array
    sound = parselmouth.Sound(data, sampling_frequency=rate)

    # Generate the Spectrogram (time_step=0.001 prevents pixelation)
    spectrogram = sound.to_spectrogram(
        window_length=0.005,
        maximum_frequency=max_freq,
        time_step=0.001,
        frequency_step=20.0,
    )

    # Extract the 2D matrix
    Sxx_power = spectrogram.values

    # Convert Power to Decibels
    Sxx_power[Sxx_power == 0] = 1e-30
    Sxx_db = 10 * np.log10(Sxx_power)

    # Apply Dynamic Range Clipping
    max_db = np.max(Sxx_db)
    min_db = max_db - dynamic_range
    Sxx_db = np.clip(Sxx_db, min_db, max_db)

    # Extract coordinates using Praat's Matrix methods
    times = spectrogram.xs()
    frequencies = spectrogram.ys()

    return times, frequencies, Sxx_db


def f0_from_signal(data: np.ndarray, rate: int):
    """Calculates Pitch (F0) using Praat's to_pitch algorithm."""
    sound = parselmouth.Sound(data, sampling_frequency=rate)
    pitch = sound.to_pitch()
    times = pitch.xs()
    frequencies = pitch.selected_array["frequency"]

    # Hide unvoiced segments (Praat returns 0 when no pitch is detected)
    frequencies[frequencies == 0] = np.nan
    return times, frequencies


def formants_from_signal(data: np.ndarray, rate: int):
    """Calculates F1, F2, and F3 using Praat's Burg algorithm."""
    sound = parselmouth.Sound(data, sampling_frequency=rate)
    formant = sound.to_formant_burg()
    times = formant.xs()

    # Extract tracks
    f1 = np.array([formant.get_value_at_time(1, t) for t in times])
    f2 = np.array([formant.get_value_at_time(2, t) for t in times])
    f3 = np.array([formant.get_value_at_time(3, t) for t in times])

    return times, f1, f2, f3


def oq_from_signal(egg_data: np.ndarray, rate: int):
    """
    Standard visualization for EGG Open Quotient relies on the DEGG (Derivative).
    Positive Peaks = Glottal Closing. Negative Peaks = Glottal Opening.
    """
    degg = np.gradient(egg_data)
    times = np.arange(len(degg)) / rate
    return times, degg


# Visualization tab
def filter_signal(data: np.ndarray, rate: int, channel_type: AppChannelTypeText):
    """
    Applies a 60Hz Lowpass zero-phase filter based on the MATLAB prototype.
    - OAF / NAF (Airflow): 4th-order Butterworth
    - IOP (Pressure): 4th-order Bessel
    """
    # Guard: If sampling rate is missing or invalid, return raw data
    if not rate or rate <= 0:
        return data

    fc = 60.0  # Cutoff frequency at 60 Hz
    order = 4

    if channel_type in (AppChannelTypeText.Naf, AppChannelTypeText.Oaf):
        # Butterworth Filter for Airflow
        # Indexing bypasses the static analyzer's tuple unpacking union errors
        ba_tuple = butter(order, fc, btype="low", fs=rate, output="ba")
        b, a = ba_tuple[0], ba_tuple[1]
        return filtfilt(b, a, data)

    elif channel_type == AppChannelTypeText.Iop:
        # Bessel Filter for Intra-Oral Pressure
        ba_tuple = bessel(order, fc, btype="low", fs=rate, output="ba")
        b, a = ba_tuple[0], ba_tuple[1]
        return filtfilt(b, a, data)

    # Microphone and EGG were not subjected to the 60Hz lowpass in the MATLAB prototype
    return data


def envelope_signal(data: np.ndarray, **kwargs):
    """
    Matches MATLAB's envelope(Data, 500, 'peak').
    Finds local maxima separated by at least 500 samples and connects
    them smoothly using cubic spline interpolation.
    """
    distance = 500

    # Find the indices of the peaks
    peaks, _ = find_peaks(data, distance=distance)

    # Guard: If the signal is completely flat or too short to have 2 peaks, return as-is
    if len(peaks) < 2:
        return data

    # Interpolate a smooth curve connecting those specific peak values
    cs = CubicSpline(peaks, data[peaks], bc_type="natural")

    # Generate the envelope over the entire length of the original data array
    envelope = cs(np.arange(len(data)))

    return envelope


def detrend_signal(data: np.ndarray, **kwargs):
    """
    Removes the linear trend from the data.
    Matches MATLAB's detrend() function exactly.
    """
    return detrend(data)


def denoise_signal(data: np.ndarray, **kwargs):
    """Reduces local noise using an adaptive Wiener filter."""
    if data.size < 3:
        return data
    return wiener(data)


def auto_apply_zero_line_offset(data: np.ndarray, **kwargs):
    """Centers a signal around zero by subtracting its mean."""
    if data.size == 0:
        return data
    return data - np.mean(data)


# Add new functions here, and the entire app updates automatically.
ACOUSTIC_PIPELINE_REGISTRY = {
    "Detrend": detrend_signal,
    "Filter": filter_signal,
    "Envelope": envelope_signal,
    "Denoise": denoise_signal,
    "Zeroline Offset Auto": auto_apply_zero_line_offset,
}
