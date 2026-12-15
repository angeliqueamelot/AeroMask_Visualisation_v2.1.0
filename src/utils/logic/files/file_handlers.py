from __future__ import annotations
from utils.logic.files.file_logic import read_config
from utils.models.data_model import WorkspaceConfigModel
from utils.logic.files.file_logic import read_scl
from utils.models.data_model import SclCalibrationDataModel
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any
from utils.enums.text_enum import AppFileFormat
from utils.logic.files.file_logic import read_hdf5_mat, read_textgrid

if TYPE_CHECKING:
    from gui.widgets.main_widget import MainWidget


class BaseFileHandler(ABC):
    """Abstract Strategy class for all file types in the application."""

    @property
    @abstractmethod
    def file_format(self) -> AppFileFormat:
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        pass

    @abstractmethod
    def read_data(self, filepath: str) -> Any:
        """Parses the file from the hard drive."""
        pass

    @abstractmethod
    def ingest_data(self, data: Any, filepath: str, main_widget: MainWidget):
        """Pushes the parsed data into the application's widgets."""
        pass


class MatFileHandler(BaseFileHandler):
    @property
    def file_format(self) -> AppFileFormat:
        return AppFileFormat.Mat

    @property
    def display_name(self) -> str:
        return "Mat"

    def read_data(self, filepath: str) -> Any:
        return read_hdf5_mat(filepath)  # Delegates to file_management.py

    def ingest_data(self, data: Any, filepath: str, main_widget: MainWidget):
        main_widget.ingest_raw_acquisition_data(data)


class TextGridFileHandler(BaseFileHandler):
    @property
    def file_format(self) -> AppFileFormat:
        return AppFileFormat.TextGrid

    @property
    def display_name(self) -> str:
        return "TextGrid"

    def read_data(self, filepath: str) -> Any:
        return read_textgrid(filepath)  # Delegates to file_management.py

    def ingest_data(self, data: Any, filepath: str, main_widget: MainWidget):
        main_widget.ingest_raw_textgrid_data(data, filepath)


class ConfigFileHandler(BaseFileHandler):
    @property
    def file_format(self) -> AppFileFormat:
        return AppFileFormat.Config

    @property
    def display_name(self) -> str:
        return "Configuration"

    def read_data(self, filepath: str) -> WorkspaceConfigModel:
        return read_config(filepath)

    def ingest_data(
        self, data: WorkspaceConfigModel, filepath: str, main_widget: "MainWidget"
    ):
        main_widget.visualization_widget.controller.ingest_config_data(data)


class SclFileHandler(BaseFileHandler):
    @property
    def file_format(self) -> AppFileFormat:
        return AppFileFormat.Scl

    @property
    def display_name(self) -> str:
        return "SCL"

    def read_data(self, filepath: str) -> SclCalibrationDataModel:
        return read_scl(filepath)

    def ingest_data(
        self, data: SclCalibrationDataModel, filepath: str, main_widget: MainWidget
    ):
        # Pass the extracted model down through the Mediator to the Visualization Controller
        main_widget.visualization_widget.controller.ingest_scl_data(data)
