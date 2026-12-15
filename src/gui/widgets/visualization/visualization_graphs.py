import PySide6  # noqa: F401  ## this is supposed to force pyqtgraph to use PySide6 instead of PyQt6
from typing import override
import math
from PySide6.QtCore import QAbstractAnimation
from PySide6.QtCore import QPointF
from utils.models.data_model import ChannelReadyAcquisitionDataModel
from utils.enums.text_enum import AppChannelTypeText
from PySide6.QtCore import QPropertyAnimation
from PySide6.QtWidgets import (
    QGroupBox,
    QVBoxLayout,
    QWidget,
    QPushButton,
    QHBoxLayout,
    QLayout,
)
import pyqtgraph as pg
import sounddevice as sd
import numpy as np
from utils.logic.audio_logic import play_audio_data
from utils.gui.layout_utils import add_widgets_to_layout
from utils.enums.text_enum import AppButtonText
from gui.widgets.shared.graphs_widget import GraphWidget

import sys
from pathlib import Path

# Ajoute le répertoire src/ au PYTHONPATH
src_path = Path(__file__).resolve().parent.parent.parent.parent  # Remonte jusqu'à src/
sys.path.append(str(src_path))


class ChannelGraphWidget(GraphWidget):
    def __init__(self):
        super().__init__()

        # Graph Visual sound parsing
        self.channel_type: AppChannelTypeText | None = None
        self.graph_parsing_line = pg.InfiniteLine(angle=90, pen="r", movable=False)
        self.parsing_animation = QPropertyAnimation(self.graph_parsing_line, b"pos")

        # Channel Specific
        self.channel_id = -1  # Default value until data is loaded

        # Events
        self.parsing_animation.finished.connect(self._stop_graph_parsing_animation)

    def get_original_y_data_copy(self):
        return self.original_data.data.copy()

    def get_original_x_data_copy(self):
        return self.original_data.timestamps.copy()

    def get_x_data_copy(self):
        return self._graph_x_data.copy()

    def get_y_data_copy(self):
        return self._graph_y_data.copy()

    def get_viewed_y_data_from_graph_viewbox(self):
        view_array_range = self.closest_axes_data_array_range_from_graph_viewbox()

        return self.get_y_data_copy_from_range(view_array_range[0], view_array_range[1])

    def get_viewed_x_data_from_graph_viewbox(self):
        view_array_range = self.closest_axes_data_array_range_from_graph_viewbox()

        return self.get_x_data_copy_from_range(view_array_range[0], view_array_range[1])

    def get_y_data_copy_from_range(self, min: int, max: int):
        return self.graph_y_data[min:max]

    def get_x_data_copy_from_range(self, min: int, max: int):
        return self.graph_x_data[min:max]

    def get_x_y_data_array_from_graph_viewbox(self) -> tuple[np.ndarray, np.ndarray]:

        return (
            self.get_viewed_y_data_from_graph_viewbox(),
            self.get_viewed_x_data_from_graph_viewbox(),
        )

    def reset_y_data_to_original_data(self):
        self.graph_y_data = self.get_original_y_data_copy()

    def reset_x_data_to_original_data(self):
        self.graph_x_data = self.get_original_x_data_copy()

    def reset_data_to_original_data(self):
        self.reset_y_data_to_original_data()
        self.reset_x_data_to_original_data()

    def set_channel_type(self, channel_type: AppChannelTypeText | None):
        self.channel_type = channel_type
        self.setTitle(
            f"Channel {self.channel_id}: {'<Select in Config>' if not self.channel_type else self.channel_type}"
        )

    def set_channel_data_and_plot(self, data_model: ChannelReadyAcquisitionDataModel):
        self.original_data = data_model
        self._graph_x_data = self.original_data.timestamps.copy()
        self._graph_y_data = self.original_data.data.copy()
        self._custom_data_plot()

    def _set_graph_axes_data(
        self, x: np.ndarray | None = None, y: np.ndarray | None = None
    ):
        self.stop_any_graph_data_read_as_sound_and_animation()
        super()._set_graph_axes_data(x, y)

    def play_graph_data_as_sound(self):
        self.stop_any_graph_data_read_as_sound_and_animation()

        play_audio_data(
            self.get_viewed_y_data_from_graph_viewbox(),
            samplerate=self.original_data.rate,
        )

        self.__play_graph_parsing_animation(
            self.closest_axes_data_array_range_from_graph_viewbox()
        )
        return

    def stop_any_graph_data_read_as_sound_and_animation(self):
        sd.stop()
        self._stop_graph_parsing_animation()

    def __play_graph_parsing_animation(self, x_range: tuple):
        self.graph_plot_widget.addItem(self.graph_parsing_line)

        animation_duration_ms = int(
            (x_range[1] - x_range[0]) * 1000 / self.original_data.rate
        )
        animation_start = x_range[0] / self.original_data.rate
        animation_end = x_range[1] / self.original_data.rate

        self.parsing_animation.setDuration(animation_duration_ms)
        self.parsing_animation.setStartValue(QPointF(animation_start, 0))
        self.parsing_animation.setEndValue(QPointF(animation_end, 0))
        self.parsing_animation.start()

    def _stop_graph_parsing_animation(self):
        # Animation stop
        if self.parsing_animation.state() == QAbstractAnimation.State.Running:
            self.parsing_animation.stop()
        # Removing parsing line
        if self.graph_parsing_line in self.graph_plot_widget.items():
            self.graph_plot_widget.removeItem(self.graph_parsing_line)

    def closest_axes_data_array_range_from_graph_viewbox(self):
        """Getting the approximate data array range based on the viewbox.
        In other words: The values returned will correspond to indexes as integers and not
        actual values directly visible on the graph, but those who correspond to them internally"""
        # This viewrange attribute will under the hood give the viewed x axis range in seconds.
        # but since we expect to get any axis' data from its array, and that x and y
        # are linked in what they represent, we know already that the index n of
        # the x's axis data array can be treated as the index n of y's ;
        # Therefore, applying the proper operations on the viewrange of x gives us the corresponding array indexes
        # of any axis' data.
        axes_range = self.graph_plot_widget.getViewBox().viewRange()[0]

        # When coming from the view box, the range is actually equivalent to the
        # index divided by the signal data rate, so we get it back
        return (
            int(math.floor(axes_range[0] * self.original_data.rate)),
            # +1 as to count the max of the range which will usually be ignored conventionaly later on
            int(math.ceil(axes_range[1] * self.original_data.rate)) + 1,
        )

    @override
    def _custom_data_plot(self, plot_legend_names: list[str] | None = None):
        super()._custom_data_plot()
        self.channel_id = self.original_data.channel_id
        # Since data has just been loaded from there, the type of the channel,
        # i.e. EGG, Microphone, DAB..., is set (or reset) to None.
        # It is expected to be updated later on by the channel config widget once it
        # has it (the class instance) assigned.
        self.set_channel_type(None)


class VisualizationGraphsWidget(QGroupBox):
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout(self)

        self.graphs_container = QWidget()
        self.graphs_layout = QVBoxLayout(self.graphs_container)
        self.channel_graph_widgets_list: list[ChannelGraphWidget] = []

        self.buttons_widget = QWidget()
        self.buttons_layout = QHBoxLayout(self.buttons_widget)
        self.buttons_layout.setVerticalSizeConstraint(
            QLayout.SizeConstraint.SetFixedSize
        )

        self.play_push_button = QPushButton(AppButtonText.Play)
        self.stop_push_button = QPushButton(AppButtonText.Stop)
        add_widgets_to_layout(
            self.buttons_layout, [self.play_push_button, self.stop_push_button]
        )

        add_widgets_to_layout(
            self.main_layout, [self.graphs_container, self.buttons_widget]
        )

    def get_channel_graph_by_id(self, channel_id: str) -> ChannelGraphWidget | None:
        return next(
            (
                graph
                for graph in self.channel_graph_widgets_list
                if str(graph.channel_id) == channel_id
            ),
            None,
        )

    def set_nb_channels(self, nb_channels: int):
        current = len(self.channel_graph_widgets_list)
        if nb_channels > current:
            for _ in range(nb_channels - current):
                self._add_channel_graph()
        elif nb_channels < current:
            for _ in range(current - nb_channels):
                self._remove_last_channel_graph()

    def _add_channel_graph(self):
        graph = ChannelGraphWidget()
        if self.channel_graph_widgets_list:
            graph.graph_plot_widget.setXLink(
                self.channel_graph_widgets_list[0].graph_plot_widget
            )
        self.graphs_layout.addWidget(graph)
        self.channel_graph_widgets_list.append(graph)

    def _remove_last_channel_graph(self):
        graph = self.channel_graph_widgets_list.pop()
        self.graphs_layout.removeWidget(graph)
        graph.deleteLater()

    def plot_channel(self, index: int, channel_model):
        """
        Receives a purely typed Dataclass from the Controller and hands it to the specific graph.
        Assumes `set_nb_channels` has already been called to prepare the UI.
        """
        target_graph = self.channel_graph_widgets_list[index]
        target_graph.set_channel_data_and_plot(channel_model)

    def set_downsampling_mode(self, mode: str):
        for graph in self.channel_graph_widgets_list:
            graph.graph_plot_widget.setDownsampling(auto=True, mode=mode)
