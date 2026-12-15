import numpy as np
from utils.enums.text_enum import AppChannelTypeText


def extract_measurement_statistics(data_model, t_start: float, t_end: float) -> dict:
    """Pure function to calculate statistics for a given time range."""
    rate = data_model.rate
    local_range_min = round(t_start * rate)
    local_range_max = round(t_end * rate)

    # Helper function
    def get_stats(channel_type):
        try:
            idx = data_model.loaded_channel_names.index(channel_type)
            arr = data_model.data[idx, local_range_min:local_range_max]
            return float(arr.max()), float(arr.min()), float(arr.mean())
        except (ValueError, IndexError):
            return None, None, None

    # Calculate PIO
    piomax, pioposmax = None, None
    try:
        pio_idx = data_model.loaded_channel_names.index(AppChannelTypeText.Iop)
        pio_arr = data_model.data[pio_idx, local_range_min:local_range_max]
        pioposmax_local = int(np.argmax(pio_arr))
        piomax = float(pio_arr[pioposmax_local])
        pioposmax = t_start + (pioposmax_local / rate)
    except (ValueError, IndexError):
        pass

    # Calculate DAN/DAB
    dan_max, dan_min, dan_mean = get_stats(AppChannelTypeText.Naf)
    dab_max, dab_min, dab_mean = get_stats(AppChannelTypeText.Oaf)

    # Return a clean dictionary of the results
    return {
        "PioMax": round(piomax, 3) if piomax else None,
        "PioPosMax": round(pioposmax, 3) if pioposmax else None,
        "DANMax": round(dan_max, 3) if dan_max else None,
        "DANMin": round(dan_min, 3) if dan_min else None,
        "DANMean": round(dan_mean, 3) if dan_mean else None,
        "DABMax": round(dab_max, 3) if dab_max else None,
        "DABMin": round(dab_min, 3) if dab_min else None,
        "DABMean": round(dab_mean, 3) if dab_mean else None,
    }
