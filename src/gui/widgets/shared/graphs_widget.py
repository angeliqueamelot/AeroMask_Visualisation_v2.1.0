from utils.config.user_preferences import USER_PREFS
from PySide6.QtGui import QPainterPath
from PySide6.QtWidgets import QGraphicsPathItem
import PySide6  # noqa: F401  ## this is supposed to force pyqtgraph to use PySide6 instead of PyQt6
from pyqtgraph import PlotDataItem
from utils.models.data_model import TextGridTierDataModel
from PySide6.QtCore import QPropertyAnimation
from utils.gui.layout_utils import add_widgets_to_layout
from PySide6 import QtCore
from PySide6.QtWidgets import QGroupBox
from PySide6 import QtGui
from PySide6.QtWidgets import (
    QVBoxLayout,
)
import pyqtgraph as pg
import numpy as np


# Sets the order/color priority
LINECOLORS = USER_PREFS.graphs.line_colors


class GraphWidget(QGroupBox):
    def __init__(self):
        super().__init__()

        # Main Layout
        self.main_layout = QVBoxLayout(self)

        # Graph Zero Line
        self.zero_line_item = pg.InfiniteLine(
            pos=0,
            angle=0,
            movable=False,
            pen=pg.mkPen("r", width=1, style=QtCore.Qt.PenStyle.DashLine),
        )

        # Graph Visual Parsing
        self.graph_parsing_line = pg.InfiniteLine(angle=90, pen="r", movable=False)
        self.parsing_animation = QPropertyAnimation(self.graph_parsing_line, b"pos")

        self._limit_xmin = None
        self._limit_xmax = None
        self._limit_ymin = None
        self._limit_ymax = None

        # Graph Widget Default Settings
        self.graph_plot_widget = pg.PlotWidget()
        self.graph_data_lines: list[PlotDataItem] = []

        # TextGrid Lines
        # self.textgrid_tier_lines = []
        self._active_textgrid_data = None
        self._textgrid_signal_proxy = None

        self._apply_graph_widget_default_settings()

        add_widgets_to_layout(
            self.main_layout,
            [self.graph_plot_widget],
        )

    def _apply_graph_widget_default_settings(self):
        self.graph_plot_widget.getPlotItem().setMenuEnabled(  # pyrefly:ignore[missing-attribute]
            False
        )
        bg = USER_PREFS.graphs.background_color
        self.graph_plot_widget.setBackground(QtGui.QColor(*bg))

        self.graph_plot_widget.showGrid(x=True, y=True)

        self.graph_plot_widget.setMouseEnabled(x=True, y=False)
        self.graph_plot_widget.setDownsampling(
            auto=True, mode=USER_PREFS.graphs.default_downsampling_mode
        )
        self.graph_plot_widget.setClipToView(True)
        self.graph_plot_widget.addItem(self.zero_line_item)
        self._set_graph_axes_data(
            x=np.linspace(0, 1),
            y=np.linspace(-1, 1),
        )

    @property
    def graph_y_data(self):
        return self._graph_y_data.copy()

    @property
    def graph_x_data(self):
        return self._graph_x_data.copy()

    @graph_y_data.setter
    def graph_y_data(self, y_data: np.ndarray):
        self._set_graph_axes_data(y=y_data)

    @graph_x_data.setter
    def graph_x_data(self, x_data: np.ndarray):
        self._set_graph_axes_data(x=x_data)

    def load_textgrid_tier_data_on_graph(
        self, textgrid_tier_data: TextGridTierDataModel
    ):
        self.unload_textgrid_tier_data_on_graph()
        self._active_textgrid_data = textgrid_tier_data

        self._textgrid_vector_lines = QGraphicsPathItem()

        pen = pg.mkPen("b", width=1, style=QtCore.Qt.PenStyle.DashLine)
        self._textgrid_vector_lines.setPen(pen)

        # pyrefly: ignore [unexpected-keyword]
        self.graph_plot_widget.addItem(self._textgrid_vector_lines, ignoreBounds=True)

        vb = self.graph_plot_widget.getViewBox()
        self._textgrid_signal_proxy = vb.sigXRangeChanged.connect(
            self._render_visible_textgrid_items
        )

        self._render_visible_textgrid_items()

    def unload_textgrid_tier_data_on_graph(self):
        """Safely cleans up lines, labels, and signals."""
        if hasattr(self, "_textgrid_vector_lines"):
            self.graph_plot_widget.removeItem(self._textgrid_vector_lines)
            del self._textgrid_vector_lines

        if hasattr(self, "_textgrid_signal_proxy") and self._textgrid_signal_proxy:
            vb = self.graph_plot_widget.getViewBox()
            try:
                vb.sigXRangeChanged.disconnect(self._render_visible_textgrid_items)
            except (TypeError, RuntimeError):
                pass
            self._textgrid_signal_proxy = None

        self._active_textgrid_data = None
        self._clear_text_labels()

    def _clear_text_labels(self):
        """Internal helper to wipe text off the screen."""
        if not hasattr(self, "_dynamic_text_items"):
            self._dynamic_text_items = []
        for label in self._dynamic_text_items:
            self.graph_plot_widget.removeItem(label)
        self._dynamic_text_items.clear()

    def _render_visible_textgrid_items(self):
        """The Just-In-Time Engine: Renders only what the camera can see using Native Qt."""
        if not self._active_textgrid_data:
            return

        vb = self.graph_plot_widget.getViewBox()
        view_min, view_max = vb.viewRange()[0]

        buffer = (view_max - view_min) * 0.1
        visible_items = [
            item
            for item in self._active_textgrid_data.items
            if (view_min - buffer) <= item.xmin <= (view_max + buffer)
        ]

        path = QPainterPath()
        y_bottom, y_top = vb.viewRange()[1]

        y_offset_conf = USER_PREFS.textgrid.vertical_line_y_offset

        for item in visible_items:
            path.moveTo(item.xmin, y_bottom - y_offset_conf)
            path.lineTo(item.xmin, y_top + y_offset_conf)

        self._textgrid_vector_lines.setPath(path)

        min_zoom = USER_PREFS.textgrid.label_minimum_zoom_duration
        if (view_max - view_min) > min_zoom:
            self._clear_text_labels()
            return

        self._clear_text_labels()

        y_offset = abs(y_top - y_bottom) * 0.05
        label_y_pos = y_bottom + y_offset

        label_color = USER_PREFS.textgrid.label_color

        for item in visible_items:
            if not (view_min <= item.xmin <= view_max):
                continue

            # (Anchor is kept as a structural UI rule, color is dynamic)
            text_item = pg.TextItem(text=item.text, color=label_color, anchor=(0, 1))
            text_item.setPos(item.xmin, label_y_pos)
            # pyrefly: ignore [unexpected-keyword]
            self.graph_plot_widget.addItem(text_item, ignoreBounds=True)
            self._dynamic_text_items.append(text_item)

    def _set_graph_axes_data(
        self, x: np.ndarray | None = None, y: np.ndarray | None = None
    ):
        if y is not None:
            self._graph_y_data = y
        if x is not None:
            self._graph_x_data = x
        self._update_graph()

    def _update_graph(self):
        self._update_graph_limits()
        self._update_graph_data_line()

    def set_graph_limits(
        self,
        xmin: float | None = None,
        xmax: float | None = None,
        ymin: float | None = None,
        ymax: float | None = None,
    ):
        self._limit_xmin = xmin
        self._limit_xmax = xmax
        self._limit_ymin = ymin
        self._limit_ymax = ymax
        self._update_graph_limits()

    def _update_graph_limits(self):
        # Helper to ensure we only override if the limit is explicitly None
        def get_limit(val, fallback):
            return float(val) if val is not None else float(fallback)

        self.graph_plot_widget.setLimits(
            xMin=get_limit(self._limit_xmin, self._graph_x_data.min()),
            xMax=get_limit(self._limit_xmax, self._graph_x_data.max()),
            yMin=get_limit(self._limit_ymin, self._graph_y_data.min()),
            yMax=get_limit(self._limit_ymax, self._graph_y_data.max()),
        )

    def _update_graph_data_line(self):
        if len(self.graph_data_lines) == 1:
            self.graph_data_lines[0].setData(self._graph_x_data, self._graph_y_data)
        else:
            # If there is more than one data line on the graph or none
            for i in range(len(self.graph_data_lines)):
                self.graph_data_lines[i].setData(
                    self._graph_x_data, self._graph_y_data[i]
                )
        return

    def _custom_data_plot(self, plot_legend_names: list[str] | None = None):
        self.graph_plot_widget.clear()
        self.graph_data_lines.clear()
        # Data is assumed to be already set at that point
        # Therefore the update function should be loaded right there
        self._update_graph_limits()
        self.graph_legend = self.graph_plot_widget.addLegend()
        self.graph_data_lines.extend(
            [
                self.graph_plot_widget.plot(
                    self._graph_x_data, self._graph_y_data, pen=pg.mkPen("k", width=1.5)
                )
            ]
            if self.graph_y_data.ndim == 1
            else [
                self.graph_plot_widget.plot(
                    self._graph_x_data,
                    self._graph_y_data[i],
                    pen=pg.mkPen(LINECOLORS[i % len(LINECOLORS)], width=1.5),
                    name=plot_legend_names[i] if plot_legend_names else None,
                )
                for i in range(self.graph_y_data.shape[0])
            ]
        )
        self.graph_plot_widget.addItem(self.zero_line_item)
