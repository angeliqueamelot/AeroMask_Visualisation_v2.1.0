from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLayout
from utils.gui.layout_utils import add_widgets_to_layout

from gui.widgets.measure.measure_config import MeasureConfigWidget
from gui.widgets.measure.measure_graphs import MeasureGraphsWidget
from gui.widgets.measure.measure_table import MeasureTableWidget
from gui.widgets.measure.measure_controller import MeasureController


class MeasureWidget(QWidget):
    def __init__(self):
        super().__init__()

        self.main_layout = QVBoxLayout(self)

        self.measure_config_widget = MeasureConfigWidget()
        self.measure_graphs_widget = MeasureGraphsWidget()

        self.table_widget = MeasureTableWidget()
        self.table_widget.main_layout.setVerticalSizeConstraint(
            QLayout.SizeConstraint.SetFixedSize
        )

        self.data_display_widget = QWidget(self)
        self.data_display_layout = QHBoxLayout(self.data_display_widget)

        add_widgets_to_layout(
            self.data_display_layout,
            [self.measure_config_widget, self.measure_graphs_widget],
        )

        add_widgets_to_layout(
            self.main_layout,
            [self.data_display_widget, self.table_widget],
        )

        # Attach the Brain
        self.controller = MeasureController(view=self)