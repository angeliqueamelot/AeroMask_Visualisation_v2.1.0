from PySide6.QtWidgets import QTabWidget
from gui.widgets.measure.measure_widget import MeasureWidget
from gui.widgets.visualization.visualization_widget import VisualizationWidget


class MainWidget(QTabWidget):
    def __init__(self):
        super().__init__()

        self.visualization_widget = VisualizationWidget()
        self.measure_widget = MeasureWidget()

        self.addTab(self.visualization_widget, "Visualization")
        self.addTab(self.measure_widget, "Measure")

        # When Measure asks for data, fetch it from Visualization, and pass it to Measure
        self.measure_widget.controller.signals.import_requested.connect(
            self._handle_measure_import
        )

    def _handle_measure_import(self):
        vis_payload = self.visualization_widget.controller.export_current_view_state()
        self.measure_widget.controller.receive_visualization_data(vis_payload)

    def ingest_raw_acquisition_data(self, data):
        """Routes raw .mat data directly to the Visualization Brain."""
        self.visualization_widget.controller.ingest_acquisition_data(data)

    def ingest_raw_textgrid_data(self, data, filename):
        """Routes TextGrid data to the Brain, and filename to the UI label."""
        self.visualization_widget.controller.ingest_textgrid_data(data)
        self.visualization_widget.textgrid_widget.set_file_loaded_label(filename)

    def set_global_downsampling_mode(self, mode: str):
        self.visualization_widget.graphs_widget.set_downsampling_mode(mode)
        self.measure_widget.measure_graphs_widget.set_downsampling_mode(mode)
