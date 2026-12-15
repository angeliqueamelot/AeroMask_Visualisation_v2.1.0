import PySide6  # noqa: F401  ## this is supposed to force pyqtgraph to use PySide6 instead of PyQt6
from typing import override
from utils.enums.text_enum import AppChannelTypeText
from utils.models.data_model import MeasureReadyDataModel
from utils.enums.text_enum import AppLabelText
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QHBoxLayout, QPushButton, QWidget
import pyqtgraph as pg
from pyqtgraph import InfiniteLine
from gui.widgets.shared.graphs_widget import GraphWidget
from utils.gui.layout_utils import add_widgets_to_layout
from utils.enums.text_enum import AppButtonText

class MeasureGraphWidget(GraphWidget):
    def __init__(self):
        super().__init__()

    def set_measure_data_and_plot(self, data_model: MeasureReadyDataModel):
        self.original_data = data_model
        self._graph_x_data = self.original_data.timestamps.copy()
        self._graph_y_data = self.original_data.data.copy()
        self._custom_data_plot()

    @override
    def _custom_data_plot(self, plot_legend_names: list[str] | None = None):
        # Guard against multi-dimensional tensors (3D data cubes, etc.)
        # Standard line plots can only handle 1D (flat array) or 2D (Samples x Channels).
        if self.original_data.data.ndim > 2:
            raise ValueError(
                f"Cannot render graph: Expected 1D or 2D data, but received {self.original_data.data.ndim}D data. "
                "The graphing engine cannot process tensors with 3 or more dimensions."
            )
        super()._custom_data_plot(
            [name.value for name in self.original_data.loaded_channel_names]
        )

    def get_data_of_channel(
        self,
        channel: AppChannelTypeText,
        range_min: float | None = None,
        range_max: float | None = None,
    ):
        range_min = 0 if range_min is None else range_min
        range_max = (
            self.original_data.timestamps.size if range_max is None else range_max
        )
        try:
            index = self.get_channel_index(channel)
            return (
                self.original_data.data[index, range_min:range_max]
                if index is not None
                else None
            )
        except IndexError:
            return None

    def get_channel_index(self, channel: AppChannelTypeText):
        try:
            return self.original_data.loaded_channel_names.index(channel)
        except ValueError:
            return None

    def add_measure_line(self, pos):
        """Ajoute une ligne verticale bleue au graphique (pour la duplication visuelle)."""
        new_line = InfiniteLine(
            pos=pos,
            angle=90,
            pen=pg.mkPen("b", width=1.1, style=Qt.PenStyle.DashLine),  # Couleur bleue
        )
        self.graph_plot_widget.addItem(new_line)
        return new_line

class MeasureMicrophoneGraphWidget(MeasureGraphWidget):
    def __init__(self):
        super().__init__()
        self.setTitle(AppLabelText.MeasureMicrophoneGraphTitle)

class MeasureTransformationGraphWidget(MeasureGraphWidget):
    def __init__(self):
        super().__init__()
        self.setTitle(AppLabelText.MeasureTransformationGraphTitle)

class MeasureOtherDataChannelGraphWidget(MeasureGraphWidget):
    range_selected = Signal(float, float, object, object)

    def __init__(self):
        super().__init__()
        self.setTitle("Other Data")
        self._two_last_lines: list[InfiniteLine] = []

        # pyrefly: ignore [missing-attribute]
        self.graph_plot_widget.scene().sigMouseClicked.connect(self._on_scene_clicked)

    def _on_scene_clicked(self, event):
        """Routes the click to the appropriate handler."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._handle_left_click(event)
        elif event.button() == Qt.MouseButton.RightButton:
            self._handle_right_click()

    def _handle_left_click(self, event):
        """Adds a new vertical line on the clicked position based on the event data."""
        if (
            getattr(self, "original_data", None) is None
            or self.original_data.is_empty()
        ):
            return

        # pyrefly: ignore [missing-attribute]
        vb = self.graph_plot_widget.plotItem.getViewBox()
        if vb.sceneBoundingRect().contains(event.scenePos()):
            mouse_point = vb.mapSceneToView(event.scenePos())

            x_val = (
                round(mouse_point.x() * self.original_data.rate)
                / self.original_data.rate
            )
            self.add_measure_line(pos=x_val)

    def _handle_right_click(self):
        """Cancels the pending measure line."""
        if len(self._two_last_lines) > 0:
            line_to_remove = self._two_last_lines.pop()
            self.graph_plot_widget.removeItem(line_to_remove)

    def add_measure_line(self, pos):
        """Register and place a new vertical line on the graph,
        if another line was present at that moment, they are matched as a measure range."""
        new_line = InfiniteLine(
            pos=pos,
            angle=90,
            pen=pg.mkPen("b", width=1.1, style=Qt.PenStyle.DashLine),  # Couleur bleue
        )
        self._two_last_lines.append(new_line)
        self.graph_plot_widget.addItem(new_line)

        if len(self._two_last_lines) == 2:
            l1, l2 = self._two_last_lines[0], self._two_last_lines[1]
            t1, t2 = l1.pos().x(), l2.pos().x()

            if t1 > t2:
                l1, l2 = l2, l1
                t1, t2 = t2, t1

            self.range_selected.emit(t1, t2, l1, l2)
            self._two_last_lines.clear()

    def empty_two_last_lines(self):
        """Clears the data structure meant to store the last two vertical lines."""
        for line in self._two_last_lines:
            self.graph_plot_widget.removeItem(line)
        self._two_last_lines.clear()

class MeasureGraphsWidget(QGroupBox):
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout(self)

        self.microphone_channel_graph = MeasureMicrophoneGraphWidget()
        self.other_data_channel_graph = MeasureOtherDataChannelGraphWidget()
        self.transformation_graph = MeasureTransformationGraphWidget()

        self.measure_graphs = [
            self.microphone_channel_graph,
            self.other_data_channel_graph,
            self.transformation_graph,
        ]

        # Graph link on x axis of the microphone by default
        for i in range(1, len(self.measure_graphs)):
            self.measure_graphs[i].graph_plot_widget.setXLink(
                self.measure_graphs[0].graph_plot_widget
            )

        # Connecter le signal pour dupliquer les lignes sur le graphique microphone
        self.other_data_channel_graph.range_selected.connect(self._sync_lines_to_microphone)

        # pyrefly: ignore [bad-argument-type]
        add_widgets_to_layout(self.main_layout, self.measure_graphs)

        self.play_push_button = QPushButton(AppButtonText.Play)
        self.stop_push_button = QPushButton(AppButtonText.Stop)
        self.play_push_button.setDisabled(True)
        self.stop_push_button.setDisabled(True)

        self.buttons_widget = QWidget()
        self.buttons_layout = QHBoxLayout(self.buttons_widget)
        add_widgets_to_layout(
            self.buttons_layout, [self.play_push_button, self.stop_push_button]
        )
        self.main_layout.addWidget(self.buttons_widget)

    def _sync_lines_to_microphone(self, t1, t2, l1, l2):
        """Duplique les lignes verticales bleues sur le graphique microphone."""
        self.microphone_channel_graph.add_measure_line(t1)
        self.microphone_channel_graph.add_measure_line(t2)

    def set_downsampling_mode(self, mode: str):
        for graph in self.measure_graphs:
            graph.graph_plot_widget.setDownsampling(auto=True, mode=mode)