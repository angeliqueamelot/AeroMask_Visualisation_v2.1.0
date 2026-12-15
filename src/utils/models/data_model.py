from utils.config.user_preferences import USER_PREFS
from utils.logic.math.acoustic_math import ACOUSTIC_PIPELINE_REGISTRY
from pydantic import Field
from dataclasses import field
from utils.enums.text_enum import AppChannelTypeText
from pydantic import BaseModel
from numpydantic import NDArray, Shape
import numpy as np
from dataclasses import dataclass
from typing import Optional


# ---
# THE EDGE MODELS (Pydantic)
# Used for ingesting raw files (WAV, CSV) where strict validation is necessary.


class RawAcquisitionMetaDataModel(BaseModel):
    # Only kept necessary data here,
    # but there still could be some stuff left within metadata
    channel_ids: NDArray[Shape("*, 1"), float]
    range: NDArray[Shape("*, 2"), float]
    rate: NDArray[Shape("1, 1"), float]

    # The following serves for the type validator and to avoid constant casting
    def get_channel_ids(self) -> np.ndarray:
        # pyrefly: ignore [bad-return]
        return self.channel_ids

    def get_range(self) -> np.ndarray:
        # pyrefly: ignore [bad-return]
        return self.range

    def get_rate(self) -> np.ndarray:
        # pyrefly: ignore [bad-return]
        return self.rate


class RawAcquisitionDataModel(BaseModel):
    data: NDArray[Shape("*, *"), float]
    metadata: RawAcquisitionMetaDataModel
    timestamps: NDArray[Shape("*, 1"), float]

    def get_data(self) -> np.ndarray:
        # pyrefly: ignore [bad-return]
        return self.data

    def get_timestamps(self) -> np.ndarray:
        # pyrefly: ignore [bad-return]
        return self.timestamps


class SclCalibrationDataModel(BaseModel):
    oral_calibration: float
    nasal_calibration: float
    oral_zero_line: float
    nasal_zero_line: float


class TextGridTierItemDataModel(BaseModel):
    text: str
    xmax: float
    xmin: float


class TextGridTierDataModel(BaseModel):
    name: str
    items: list[TextGridTierItemDataModel]
    interval_tier: bool

    def items_in_range(self, range: tuple[float, float]):
        return [item for item in self.items if range[0] < item.xmin < range[1]]

    def copy_from_range(self, range: tuple[float, float]):
        # !WARNING Doesn't take into account the possbility of range max being out of view on a graph, by design
        filtered_items = self.items_in_range(range)
        return self.model_copy(update={"items": filtered_items}, deep=True)


class RawTextGridDataModel(BaseModel):
    tiers: list[TextGridTierDataModel]
    xmax: float
    xmin: float

    def get_tier_by_name(self, name: str):
        # It is assumed that a name is unique, but returning multiple occurences
        # could be a future improvment if needed
        return next((tier for tier in self.tiers if tier.name == name), None)


class ChannelSavedStateModel(BaseModel):
    assigned_id: Optional[str] = None
    calibration: Optional[float] = None
    zero_line: Optional[float] = None
    active_functions: list[str] = Field(default_factory=list)


class WorkspaceConfigModel(BaseModel):
    """Represents the entire saved state of the visualization configuration."""

    # Maps the AppChannelTypeText string value to its saved state
    channels: dict[str, ChannelSavedStateModel]


# ---
# THE CORE MODELS (Dataclasses)
# Used for internal memory transfers. Zero validation overhead, native speeds.


@dataclass
class ChannelReadyAcquisitionDataModel:
    data: np.ndarray
    channel_id: int
    timestamps: np.ndarray
    rate: int


@dataclass
class MeasureReadyDataModel:
    data: np.ndarray = field(default_factory=lambda: np.array([]))
    timestamps: np.ndarray = field(default_factory=lambda: np.array([]))
    loaded_channel_names: list[AppChannelTypeText] = field(default_factory=list)
    import_range: tuple[int, int] = (-1, -1)
    rate: int = 0

    def is_empty(self) -> bool:
        return (
            self.data.size == 0
            and self.timestamps.size == 0
            and len(self.loaded_channel_names) == 0
            and self.import_range == (-1, -1)
            and self.rate <= 0
        )


@dataclass
class MeasureTake:
    id: int
    PositionClick1: float
    PositionClick2: float
    Duration: float
    PioMax: Optional[float] = None
    PioPosMax: Optional[float] = None
    DANMax: Optional[float] = None
    DANMin: Optional[float] = None
    DANMean: Optional[float] = None
    DABMax: Optional[float] = None
    DABMin: Optional[float] = None
    DABMean: Optional[float] = None


# ---
# THE MEDIATOR PAYLOADS (Dataclasses)
# Strictly typed envelopes for passing data between View Controllers safely.


@dataclass
class ChannelExportPayload:
    channel_type: AppChannelTypeText
    y_data: np.ndarray
    x_data: np.ndarray
    original_y: np.ndarray
    original_x: np.ndarray
    rate: int
    import_range: tuple[int, int]


@dataclass
class VisualizationExportPayload:
    mic_data: Optional[ChannelExportPayload] = None
    other_channels: list[ChannelExportPayload] = field(default_factory=list)
    textgrid_tier: Optional[TextGridTierDataModel] = None
    dataset_id: str = ""


@dataclass
class BaseChannelConfigPayload:
    assigned_id: Optional[str] = None
    active_functions: list[str] = field(default_factory=list)

    def apply_transform(
        self, raw_data: np.ndarray, rate: int, channel_type: AppChannelTypeText
    ) -> np.ndarray:
        transformed_data = raw_data
        for func_name, func in ACOUSTIC_PIPELINE_REGISTRY.items():
            if func_name in self.active_functions:
                transformed_data = func(
                    data=transformed_data, rate=rate, channel_type=channel_type
                )
        return transformed_data


@dataclass
class MaskSpecificChannelConfigPayload(BaseChannelConfigPayload):
    calibration: float = field(
        default_factory=lambda: USER_PREFS.calibration.default_calibration_value
    )
    zero_line: float = field(
        default_factory=lambda: USER_PREFS.calibration.default_zero_line_value
    )

    def apply_transform(
        self, raw_data: np.ndarray, rate: int, channel_type: AppChannelTypeText
    ) -> np.ndarray:
        # Apply calibration and zero-line offset FIRST
        transformed_data = (raw_data * self.calibration) - self.zero_line

        return super().apply_transform(transformed_data, rate, channel_type)
