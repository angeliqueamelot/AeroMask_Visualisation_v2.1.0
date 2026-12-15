import csv
import datetime
import numpy as np
from utils.models.data_model import ChannelExportPayload
from utils.models.data_model import WorkspaceConfigModel
from utils.models.data_model import SclCalibrationDataModel
from utils.enums.text_enum import AppTextGridText
from utils.models.data_model import RawTextGridDataModel
from utils.models.data_model import TextGridTierDataModel
from utils.models.data_model import TextGridTierItemDataModel

import scipy.io.wavfile as wavfile

from utils.models.data_model import RawAcquisitionDataModel
from utils.models.data_model import RawAcquisitionMetaDataModel
import mytextgrid as mtg
import h5py
import re


# function found on stack overflow which has proven to work as expected *so far*
def read_hdf5_mat(filename: str) -> RawAcquisitionDataModel:
    # convert_to_dict can call itself recursively yet we want to keep paths static here
    paths = {}

    def __convert_to_dict(path=""):
        p = path or "/"
        paths[p] = data_dict = {}
        for key, value in file[p].items():
            if type(value).__name__ == "Group":
                data_dict[key] = __convert_to_dict(f"{path}/{key}")  # Nested struct
                continue
            value = value[()]  # It's a Numpy array now
            if value.dtype == "object":
                # HDF5ObjectReferences are converted into a list of actual pointers
                data_dict[key] = [
                    r and paths.get(file[r].name, file[r].name) for r in value.flat
                ]
            else:
                # Matrices and other numeric arrays
                data_dict[key] = value if value.ndim < 2 else value.swapaxes(-1, -2)

        return data_dict

    with h5py.File(filename, "r") as file:
        data_dict = __convert_to_dict()
        data_array = data_dict["data"]

        metadata = RawAcquisitionMetaDataModel(
            channel_ids=data_dict["metadata"]["Channel"],
            range=data_dict["metadata"]["Range"],
            rate=data_dict["metadata"]["Rate"],
        )

        timestamps = data_dict["timestamps"]

        return RawAcquisitionDataModel(
            data=data_array, metadata=metadata, timestamps=timestamps
        )


def read_legacy_mat(filename: str):
    # TODO with scipy
    return


def read_textgrid(filename: str) -> RawTextGridDataModel:

    # If any reading issue, one may check the mytextgrid repo to check for issues
    textgrid_content = mtg.read_textgrid(filename)
    if textgrid_content is None:
        raise ValueError(
            "The TextGrid file could not be parsed. "
            "It may be corrupted, empty, or not saved in a valid standard Praat TextGrid format."
        )

    # The previous read function already gives a sort of model, but the tiers are less explicit
    # So we use our custom models

    # It is needed that the textgrind content is setup as a matching dict if
    # ever the data is retrieved manually instead of with a the mytextgrid (/mtg) library
    textgrid_as_dict = textgrid_content.to_dict()

    tiers = [
        TextGridTierDataModel(
            name=tier["name"],
            items=[
                TextGridTierItemDataModel(
                    text=item["text"]
                    if item["text"].strip() != ""
                    else AppTextGridText.DefaultSilence,
                    xmax=item["xmax"],
                    xmin=item["xmin"],
                )
                for item in tier["items"]
            ],
            interval_tier=tier["interval_tier"],
        )
        for tier in textgrid_as_dict["tiers"]
    ]
    xmax = textgrid_as_dict["xmax"]
    xmin = textgrid_as_dict["xmin"]

    return RawTextGridDataModel(tiers=tiers, xmax=xmax, xmin=xmin)


def read_config(filename: str) -> WorkspaceConfigModel:
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()
        # model_validate_json strictly checks the types before building the object
        return WorkspaceConfigModel.model_validate_json(content)


def read_scl(filename: str) -> SclCalibrationDataModel:
    """Extracts the Grand Averages (Co/Cn) and DC Offsets from an SCL text dump."""
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()

    # Extract the Calibration
    # There could be a library to handle reading scl files better
    # but to go faster, this approach was adopted for now
    # Regex breakdown:
    # gAve_Co\s*=\s* -> Finds "gAve_Co", ignores any spaces, finds "=", ignores spaces
    # ([\d\.]+)       -> Captures the actual number (digits and decimals)
    co_match = re.search(r"gAve_Co\s*=\s*([\d\.]+)", content)
    cn_match = re.search(r"gAve_Cn\s*=\s*([\d\.]+)", content)

    if not co_match or not cn_match:
        raise ValueError(
            "Could not find 'gAve_Co' or 'gAve_Cn' calibration values in the file."
        )

    # Extract the DC Offsets (Zero Lines)
    # findall returns a list of all matches, since there is one for the Oral drive and one for the Nasal drive
    oral_offsets = re.findall(
        r"3a\)-- DC offset cancellation in oral air-pressure signal--\s*DC offset=([-.\d]+)",
        content,
    )
    nasal_offsets = re.findall(
        r"3b\)-- DC offset cancellation in nasal air-pressure signal--\s*DC offset=([-.\d]+)",
        content,
    )

    # Average them together (defaulting to 0.0 if for some reason they are missing)
    oral_zero = (
        sum(float(x) for x in oral_offsets) / len(oral_offsets) if oral_offsets else 0.0
    )
    nasal_zero = (
        sum(float(x) for x in nasal_offsets) / len(nasal_offsets)
        if nasal_offsets
        else 0.0
    )

    return SclCalibrationDataModel(
        oral_calibration=float(co_match.group(1)),
        nasal_calibration=float(cn_match.group(1)),
        oral_zero_line=oral_zero,
        nasal_zero_line=nasal_zero,
    )


def write_wav_file(filename: str, mic_data: ChannelExportPayload):
    """Writes the given payload data to a standard WAV audio file."""
    if mic_data.y_data.size == 0:
        raise ValueError("No audio data to export.")

    # SciPy requires the data to be float32 or int16.
    # Casting to float32 ensures we don't get overflow/distortion during export.
    audio_data = mic_data.y_data.astype(np.float32)
    wavfile.write(filename, mic_data.rate, audio_data)


def write_hdf5_mat(filename: str, raw_model: RawAcquisitionDataModel):
    """
    Saves the cut data as a modern HDF5 (MATLAB v7.3 compatible) file.
    Transposes matrices for Python compatibility and injects the MATLAB 512-byte header.
    WARNING: Only data/metadata actually used by the app will be included in the future mat file with the following logic
    WARNING: This does not save an offset of where the data was cut meaning the first data point will
        be at ~0.0s, while the name of the file will mark it by default, this make TextGrid files related to the source data useless. TextGrid could be remade, or an offset may be
        stored within the metadata when writting the file
    """
    # Write the HDF5 data, leaving 512 bytes empty at the start for the MATLAB header
    with h5py.File(filename, "w", userblock_size=512) as f:
        # Core arrays (Transposed to match MATLAB column-major format)
        f.create_dataset("data", data=raw_model.get_data().T)
        f.create_dataset("timestamps", data=raw_model.get_timestamps().T)

        # Nested metadata group
        metadata_group = f.create_group("metadata")
        metadata_group.create_dataset(
            "Channel", data=raw_model.metadata.get_channel_ids().T
        )
        metadata_group.create_dataset("Rate", data=raw_model.metadata.get_rate().T)
        metadata_group.create_dataset("Range", data=raw_model.metadata.get_range().T)

    # Inject the native MATLAB v7.3 Header into the reserved 512-byte userblock
    # This prevents MATLAB from rejecting the file as "Not a MAT-file"
    timestamp_str = datetime.datetime.now().strftime("%a %b %d %H:%M:%S %Y")
    header_str = f"MATLAB 7.3 MAT-file, Platform: PCWIN64, Created on: {timestamp_str} HDF5 schema 1.00 ."

    # Pad it exactly to 512 bytes with null characters
    header_bytes = header_str.encode("utf-8").ljust(512, b"\x00")

    with open(filename, "r+b") as f:
        f.write(header_bytes)


def write_config_file(filename: str, config_data: WorkspaceConfigModel):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(config_data.model_dump_json(indent=4))


def write_csv_file(
    filename: str,
    headers: list[str],
    data: list[list[str]],
    metadata: dict | None = None,
):
    """
    Writes table data to a CSV.
    Uses utf-8-sig to ensure Excel correctly recognizes special characters
    which may break csv separations otherwise.
    """
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=",", quoting=csv.QUOTE_MINIMAL)

        if metadata:
            for key, value in metadata.items():
                # Place the key and value in columns 1 and 2, pad the rest with empty strings.
                # Prefixing with '#' marks it visually as a comment/metadata row.
                pad_length = max(0, len(headers) - 2)
                row = [f"# {key}:", str(value)] + [""] * pad_length
                writer.writerow(row)

            # Add an empty row for a clean visual break before the table starts
            writer.writerow([""] * len(headers))

        # Write the actual table
        writer.writerow(headers)
        writer.writerows(data)
