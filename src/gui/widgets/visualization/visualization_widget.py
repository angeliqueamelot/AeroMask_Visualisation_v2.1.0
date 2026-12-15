from PySide6.QtWidgets import QWidget, QHBoxLayout, QScrollArea
from gui.widgets.visualization.visualization_config import VisualizationConfigWidget
from gui.widgets.visualization.visualization_graphs import VisualizationGraphsWidget
from gui.widgets.shared.textgrid_widget import TextGridWidget
from gui.widgets.visualization.visualization_controller import VisualizationController


class VisualizationWidget(QWidget):
    def __init__(self):
        super().__init__()

        self.main_layout = QHBoxLayout(self)

        # Sub-Views
        self.config_widget = VisualizationConfigWidget()
        self.graphs_widget = VisualizationGraphsWidget()
        self.textgrid_widget = TextGridWidget()

        self.textgrid_widget.setVisible(False)

        # Zone de défilement pour le panneau de gauche (évite l'écrasement)
        config_scroll_area = QScrollArea()
        config_scroll_area.setWidget(self.config_widget)
        config_scroll_area.setWidgetResizable(True)
        config_scroll_area.setMinimumWidth(250)
        config_scroll_area.setMaximumWidth(280)

        # Layout
        self.main_layout.addWidget(config_scroll_area, 0)
        self.main_layout.addWidget(self.graphs_widget, 1)
        self.main_layout.addWidget(self.textgrid_widget, 0)

        # Controller
        self.controller = VisualizationController(view=self)