from utils.config.user_preferences import USER_PREFS
from utils.logic.math.acoustic_math import oq_from_signal
from PySide6.QtWidgets import QMessageBox
from utils.enums.text_enum import AppChannelTypeText
from utils.logic.math.acoustic_math import formants_from_signal
from utils.logic.math.acoustic_math import f0_from_signal
from gui.widgets.measure.measure_graphs import MeasureTransformationGraphWidget
from utils.models.data_model import MeasureReadyDataModel
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QRectF
from abc import ABC, abstractmethod

from utils.logic.math.acoustic_math import spectrogram_from_signal


class AcousticTransformationStrategy(ABC):
    @abstractmethod
    def apply_transformation(
        self,
        mic_data: MeasureReadyDataModel,
        other_data: MeasureReadyDataModel,
        target_graph: MeasureTransformationGraphWidget,
    ):
        pass


class NoTransformationStrategy(AcousticTransformationStrategy):
    def apply_transformation(
        self,
        mic_data: MeasureReadyDataModel,
        other_data: MeasureReadyDataModel,
        target_graph: MeasureTransformationGraphWidget,
    ):
        target_graph.graph_plot_widget.setClipToView(True)

        vb = target_graph.graph_plot_widget.getViewBox()

        # Grab the exact boundary indices
        start_idx, end_idx = mic_data.import_range

        # Calculate seconds based on the slice
        x_start = start_idx / mic_data.rate
        x_end = (end_idx - 1) / mic_data.rate

        # Lock the X limits to the imported cut only
        vb.setLimits(xMin=x_start, xMax=x_end, yMin=None, yMax=None)
        vb.enableAutoRange(y=True)
        # pyrefly: ignore [bad-keyword-argument]
        target_graph.graph_plot_widget.setYRange(-1, 1, padding=0)


class SpectrogramStrategy(AcousticTransformationStrategy):
    def apply_transformation(
        self,
        mic_data: MeasureReadyDataModel,
        other_data: MeasureReadyDataModel,
        target_graph: MeasureTransformationGraphWidget,
    ):
        target_graph.graph_plot_widget.setClipToView(False)
        start_idx, end_idx = mic_data.import_range
        rate = mic_data.rate

        audio_segment = np.squeeze(mic_data.data)[start_idx:end_idx]
        time_segment = mic_data.timestamps[start_idx:end_idx]

        times, frequencies, Sxx_db = spectrogram_from_signal(audio_segment, rate)

        img_item = pg.ImageItem(image=Sxx_db.T)

        lut = np.zeros((256, 3), dtype=np.uint8)
        lut[:, 0] = np.linspace(255, 0, 256)
        lut[:, 1] = np.linspace(255, 0, 256)
        lut[:, 2] = np.linspace(255, 0, 256)
        img_item.setLookupTable(lut)
        img_item.setLevels([np.min(Sxx_db), np.max(Sxx_db)])

        x_start = time_segment[0]
        width = time_segment[-1] - time_segment[0]
        height = frequencies[-1] - frequencies[0]

        img_item.setRect(QRectF(x_start, frequencies[0], width, height))
        target_graph.graph_plot_widget.addItem(img_item)

        vb = target_graph.graph_plot_widget.getViewBox()

        # We re-apply the strict xMin and xMax boundaries, needed to prevent user from unzooming infinitely
        vb.setLimits(xMin=x_start, xMax=time_segment[-1], yMin=0, yMax=frequencies[-1])
        vb.enableAutoRange(y=False)
        # pyrefly: ignore [bad-keyword-argument]
        target_graph.graph_plot_widget.setYRange(0, frequencies[-1], padding=0)


class F0Strategy(AcousticTransformationStrategy):
    def apply_transformation(self, mic_data, other_data, target_graph):
        target_graph.graph_plot_widget.setClipToView(True)
        start_idx, end_idx = mic_data.import_range

        audio_segment = np.squeeze(mic_data.data)[start_idx:end_idx]
        times, frequencies = f0_from_signal(audio_segment, mic_data.rate)

        x_start = start_idx / mic_data.rate
        times += x_start  # Offset to match graph position

        prefs = USER_PREFS.transformations
        style = prefs.f0_plot_style.lower()

        # Dynamically build the Pen (Line) and Symbol (Points)
        f0_pen = (
            pg.mkPen(prefs.f0_color, width=prefs.f0_line_width)
            if style in ["line", "both"]
            else None
        )
        f0_sym = prefs.f0_point_symbol if style in ["points", "both"] else None

        target_graph.graph_plot_widget.plot(
            times,
            frequencies,
            pen=f0_pen,
            symbol=f0_sym,
            symbolSize=prefs.f0_point_size,
            symbolBrush=prefs.f0_color,
            symbolPen=None,
        )
        vb = target_graph.graph_plot_widget.getViewBox()
        vb.setLimits(
            xMin=x_start,
            xMax=times[-1] if len(times) > 0 else x_start + 1,
            yMin=0,
            yMax=None,
        )
        vb.enableAutoRange(y=True)


class FormantStrategy(AcousticTransformationStrategy):
    def apply_transformation(self, mic_data, other_data, target_graph):
        target_graph.graph_plot_widget.setClipToView(True)
        start_idx, end_idx = mic_data.import_range

        audio_segment = np.squeeze(mic_data.data)[start_idx:end_idx]
        times, f1, f2, f3 = formants_from_signal(audio_segment, mic_data.rate)

        x_start = start_idx / mic_data.rate
        times += x_start

        prefs = USER_PREFS.transformations
        style = prefs.formant_plot_style.lower()

        # Dynamically build the shared Symbol, and individual Pens
        f_sym = prefs.formant_point_symbol if style in ["points", "both"] else None

        pen_f1 = (
            pg.mkPen(prefs.formant_f1_color, width=prefs.formant_line_width)
            if style in ["line", "both"]
            else None
        )
        pen_f2 = (
            pg.mkPen(prefs.formant_f2_color, width=prefs.formant_line_width)
            if style in ["line", "both"]
            else None
        )
        pen_f3 = (
            pg.mkPen(prefs.formant_f3_color, width=prefs.formant_line_width)
            if style in ["line", "both"]
            else None
        )

        target_graph.graph_plot_widget.plot(
            times,
            f1,
            pen=pen_f1,
            symbol=f_sym,
            symbolSize=prefs.formant_point_size,
            symbolBrush=prefs.formant_f1_color,
            symbolPen=None,
        )
        target_graph.graph_plot_widget.plot(
            times,
            f2,
            pen=pen_f2,
            symbol=f_sym,
            symbolSize=prefs.formant_point_size,
            symbolBrush=prefs.formant_f2_color,
            symbolPen=None,
        )
        target_graph.graph_plot_widget.plot(
            times,
            f3,
            pen=pen_f3,
            symbol=f_sym,
            symbolSize=prefs.formant_point_size,
            symbolBrush=prefs.formant_f3_color,
            symbolPen=None,
        )

        vb = target_graph.graph_plot_widget.getViewBox()
        vb.setLimits(
            xMin=x_start,
            xMax=times[-1] if len(times) > 0 else x_start + 1,
            yMin=0,
            yMax=8000,
        )
        vb.enableAutoRange(y=True)


class OQStrategy(AcousticTransformationStrategy):
    def apply_transformation(self, mic_data, other_data, target_graph):
        if (
            other_data.is_empty()
            or AppChannelTypeText.Egg not in other_data.loaded_channel_names
        ):
            QMessageBox.warning(
                target_graph,
                "EGG Missing",
                "Open Quotient requires the EGG channel to be imported.",
            )
            return

        target_graph.graph_plot_widget.setClipToView(True)

        egg_idx = other_data.loaded_channel_names.index(AppChannelTypeText.Egg)
        start_idx, end_idx = other_data.import_range

        egg_segment = np.squeeze(other_data.data[egg_idx])[start_idx:end_idx]
        times, degg = oq_from_signal(egg_segment, other_data.rate)

        x_start = start_idx / other_data.rate
        times += x_start

        prefs = USER_PREFS.transformations

        # Plot the DEGG using dynamic Pydantic preferences
        target_graph.graph_plot_widget.plot(
            times, degg, pen=pg.mkPen(prefs.oq_line_color, width=prefs.oq_line_width)
        )

        vb = target_graph.graph_plot_widget.getViewBox()
        vb.setLimits(
            xMin=x_start,
            xMax=times[-1] if len(times) > 0 else x_start + 1,
            yMin=None,
            yMax=None,
        )
        vb.enableAutoRange(y=True)
