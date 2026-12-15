from __future__ import annotations
from gui.widgets.measure.measure_renderers import OQStrategy
from gui.widgets.measure.measure_renderers import FormantStrategy
from gui.widgets.measure.measure_renderers import F0Strategy
from utils.config.user_preferences import USER_PREFS
import datetime
import os
from utils.logic.files.file_logic import write_csv_file
from PySide6.QtWidgets import QFileDialog
from utils.logic.math.measure_math import extract_measurement_statistics
from utils.models.data_model import TextGridTierDataModel
from PySide6.QtWidgets import QMessageBox
from gui.widgets.measure.measure_renderers import SpectrogramStrategy
from gui.widgets.measure.measure_renderers import NoTransformationStrategy
from gui.widgets.measure.measure_graphs import MeasureOtherDataChannelGraphWidget
from utils.models.data_model import ChannelExportPayload
from utils.models.data_model import VisualizationExportPayload
import numpy as np
import sounddevice as sd
from utils.logic.audio_logic import play_audio_data
from typing import TYPE_CHECKING
from PySide6.QtCore import Qt, QObject, Signal
import pyqtgraph as pg
from utils.models.data_model import MeasureTake, MeasureReadyDataModel
from utils.enums.text_enum import AppChannelTypeText

if TYPE_CHECKING:
    from gui.widgets.measure.measure_widget import MeasureWidget


# Custom Signal Emitter for the Controller
class MeasureSignals(QObject):
    import_requested = Signal()


class MeasureController:
    def __init__(self, view: MeasureWidget):
        self.view = view
        self.measure_takes: list[MeasureTake] = []
        self._next_id = 0
        self.signals = MeasureSignals()

        # Local cache for the TextGrid so we don't rely on Tab Visualization
        self.cached_textgrid_tier: TextGridTierDataModel | None = None

        self._current_dataset_id: str | None = None

        self._ui_lines = {}

        self._connect_signals()

        self._setup_strategy_map()

    def _setup_strategy_map(self):
        """Links the UI Radio Buttons strictly to their algorithmic Strategies."""
        config_box = self.view.measure_config_widget.microphone_transformation_groupbox
        self.strategy_map = {
            config_box.radio_button_no: NoTransformationStrategy(),
            config_box.radio_button_spectrogram: SpectrogramStrategy(),
            config_box.radio_button_f0: F0Strategy(),
            config_box.radio_button_formants: FormantStrategy(),
            config_box.radio_button_oq: OQStrategy(),
        }

    def _connect_signals(self):
        self.view.measure_graphs_widget.other_data_channel_graph.range_selected.connect(
            self.calculate_and_add_measurement
        )
        self.view.table_widget.measure_deleted.connect(self.delete_measurement)
        self.view.table_widget.measure_highlighted.connect(self.highlight_measurement)
        self.view.table_widget.measure_zoomed.connect(self.zoom_measurement)
        self.view.measure_graphs_widget.play_push_button.clicked.connect(
            self.play_microphone
        )
        self.view.measure_graphs_widget.stop_push_button.clicked.connect(
            self.stop_playback
        )

        self.view.measure_config_widget.data_selection_groupbox.plot_data_push_button.clicked.connect(
            lambda checked=False: self.signals.import_requested.emit()
        )
        self.view.measure_config_widget.microphone_transformation_groupbox.process_transformation_push_button.clicked.connect(
            self.process_microphone_transformation
        )
        self.view.measure_config_widget.graph_options_groupbox.checkbox_textgrid_mic.checkStateChanged.connect(
            self._toggle_textgrid_display
        )
        self.view.measure_config_widget.graph_options_groupbox.checkbox_textgrid_other.checkStateChanged.connect(
            self._toggle_textgrid_display
        )
        self.view.table_widget.save_requested.connect(self._trigger_save_csv)

    def receive_visualization_data(self, payload: VisualizationExportPayload):
        """Receives data and orchestrates the safe import and rendering pipeline."""

        # 1. Early Exit Guards
        if not payload.mic_data and not payload.other_channels:
            QMessageBox.warning(
                self.view, "No Data", "Please assign at least one channel."
            )
            return

        if not self._validate_requested_channels_exist(payload):
            return

        if not self._handle_dataset_change_warnings(payload):
            return

        # 2. Execution Pipeline
        self._reset_graph_views()
        self._import_data_layers(payload)
        self._restore_measurement_lines()

        # 3. Final State Synchronization
        self.cached_textgrid_tier = payload.textgrid_tier
        self._update_graph_options_ui(has_textgrid=(payload.textgrid_tier is not None))
        self._toggle_textgrid_display()

    def _import_data_layers(self, payload: VisualizationExportPayload):
        """Handles the logic of determining the time-range and triggering imports."""
        checkboxes = self.view.measure_config_widget.data_selection_groupbox.importation_checkboxes
        mic_checkbox = checkboxes.get(AppChannelTypeText.Microphone)
        mic_requested = (
            mic_checkbox and mic_checkbox.checkState() == Qt.CheckState.Checked
        )

        # Handle Microphone Graph: Plot if requested, CLEAR if not
        if mic_requested and payload.mic_data:
            import_range = payload.mic_data.import_range
            self._import_microphone_data(payload.mic_data, import_range)
        else:
            self.view.measure_graphs_widget.microphone_channel_graph.graph_plot_widget.clear()
            self.view.measure_graphs_widget.microphone_channel_graph.original_data = (
                MeasureReadyDataModel()
            )
            # Also lock the button since the mic is gone
            self.view.measure_config_widget.microphone_transformation_groupbox.process_transformation_push_button.setDisabled(
                True
            )
            self.view.measure_graphs_widget.play_push_button.setDisabled(True)
            self.view.measure_graphs_widget.stop_push_button.setDisabled(True)

            # Use 'Other Data' for range calculation if Mic is missing
            valid_requested = [
                cp
                for cp in payload.other_channels
                if (cb := checkboxes.get(cp.channel_type))
                and cb.checkState() == Qt.CheckState.Checked
            ]
            import_range = (
                valid_requested[0].import_range if valid_requested else (0, 100)
            )

        # 2. Handle Other Channels
        self._import_other_data(payload.other_channels, import_range)

    def _update_graph_options_ui(self, has_textgrid: bool):
        """Handles the enabling/disabling of the Graph Options overlay."""
        options_box = self.view.measure_config_widget.graph_options_groupbox

        options_box.checkbox_textgrid_mic.setEnabled(has_textgrid)
        options_box.checkbox_textgrid_other.setEnabled(has_textgrid)

        if not has_textgrid:
            options_box.checkbox_textgrid_mic.setChecked(False)
            options_box.checkbox_textgrid_other.setChecked(False)

    def _validate_requested_channels_exist(
        self, payload: VisualizationExportPayload
    ) -> bool:
        """Checks if the user selected checkboxes for data that hasn't been loaded/assigned."""
        missing_items = []
        checkboxes = self.view.measure_config_widget.data_selection_groupbox.importation_checkboxes

        # Check non Microphone Channels (DAN, DAB, PIO, EGG)
        requested_channels = [
            c_type
            for c_type, cb in checkboxes.items()
            if c_type != AppChannelTypeText.Microphone
            and cb.checkState() == Qt.CheckState.Checked
        ]

        available_channels = [cp.channel_type for cp in payload.other_channels]

        # Find any requested channels that are missing from the payload
        missing_items.extend(
            [
                c_type.value
                for c_type in requested_channels
                if c_type not in available_channels
            ]
        )

        # Block and Warn if mismatches exist
        if missing_items:
            missing_str = "\n".join([f"• {item}" for item in missing_items])
            QMessageBox.warning(
                self.view,
                "Unassigned Data Requested",
                "You are trying to plot data that has not been assigned in the Visualization tab:\n\n"
                f"{missing_str}\n\n"
                "Please uncheck these items, or go back and assign them in the Visualization configuration before plotting.",
            )
            return False

        return True

    def _handle_dataset_change_warnings(
        self, payload: VisualizationExportPayload
    ) -> bool:
        """Evaluates incoming data against the current state and prompts the user if data loss will occur."""
        incoming_id = payload.dataset_id

        # Scenario 1: User imported an entirely different dataset
        if (
            self._current_dataset_id is not None
            and incoming_id != self._current_dataset_id
        ):
            return self._verify_and_execute_reset(
                incoming_id,
                "Dataset Changed",
                "You are importing data from a new file or transformed dataset. "
                "Continuing will erase your current measurement table.\n\nDo you want to proceed?",
            )

        # Scenario 2: Same dataset, but the user unchecked a previously plotted channel
        if self._current_dataset_id is not None and self._were_channels_removed(
            payload
        ):
            return self._verify_and_execute_reset(
                incoming_id,
                "Data Removed",
                "You are plotting data with fewer channels than before. "
                "Continuing will erase your current measurement table to prevent corrupted math.\n\nDo you want to proceed?",
            )

        # Scenario 3: First time load, or safe additive load (no data loss)
        if self._current_dataset_id is None:
            self._current_dataset_id = incoming_id

        return True

    def _verify_and_execute_reset(self, new_id: str, title: str, message: str) -> bool:
        """Prompts the user if data is at risk, and performs the table reset if they agree."""
        if self.measure_takes:
            reply = QMessageBox.warning(
                self.view,
                title,
                message,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                return False

        self._delete_all_measurements()
        self._current_dataset_id = new_id
        return True

    def _were_channels_removed(self, payload: VisualizationExportPayload) -> bool:
        """Determines if the user unchecked a channel that is currently plotted on the graph."""
        checkboxes = self.view.measure_config_widget.data_selection_groupbox.importation_checkboxes

        requested_channels = [
            cp.channel_type
            for cp in payload.other_channels
            if (cb := checkboxes.get(cp.channel_type))
            and cb.checkState() == Qt.CheckState.Checked
        ]

        other_graph = self.view.measure_graphs_widget.other_data_channel_graph
        currently_loaded = other_graph.original_data.loaded_channel_names

        return any(c for c in currently_loaded if c not in requested_channels)

    def _reset_graph_views(self):
        """Clears all graphs and internal line states before drawing new data."""
        other_graph = self.view.measure_graphs_widget.other_data_channel_graph
        other_graph.empty_two_last_lines()
        other_graph.graph_plot_widget.clear()

        trans_graph = self.view.measure_graphs_widget.transformation_graph
        trans_graph.graph_plot_widget.clear()
        trans_graph.graph_plot_widget.getViewBox().setLimits(
            xMin=None, xMax=None, yMin=None, yMax=None
        )

    def _restore_measurement_lines(self):
        """Re-attaches surviving measure lines to the newly cleared graph."""
        if not self.measure_takes:
            return

        graph_plot = (
            self.view.measure_graphs_widget.other_data_channel_graph.graph_plot_widget
        )
        for l1, l2 in self._ui_lines.values():
            graph_plot.addItem(l1)
            graph_plot.addItem(l2)

    def _import_microphone_data(
        self, mic_data: ChannelExportPayload, import_range: tuple[int, int]
    ):
        mic_measure_data = MeasureReadyDataModel(
            data=mic_data.y_data,  # Using dot notation
            timestamps=mic_data.x_data,  # Using dot notation
            loaded_channel_names=[AppChannelTypeText.Microphone],
            import_range=import_range,
            rate=mic_data.rate,  # Using dot notation
        )

        mic_graph = self.view.measure_graphs_widget.microphone_channel_graph

        process_btn = self.view.measure_config_widget.microphone_transformation_groupbox.process_transformation_push_button

        # Ensure we clear the graph and disable the button if the data is invalid
        if mic_data is None:
            mic_graph.graph_plot_widget.clear()
            process_btn.setDisabled(True)
            return

        mic_graph.set_measure_data_and_plot(mic_measure_data)
        self.view.measure_graphs_widget.play_push_button.setEnabled(True)
        self.view.measure_graphs_widget.stop_push_button.setEnabled(True)

        # Apply specific limits
        rate = mic_graph.original_data.rate
        xmin = import_range[0] / rate
        xmax = (import_range[1] - 1) / rate

        mic_graph.set_graph_limits(xmin=xmin, xmax=xmax)
        # pyrefly: ignore [bad-keyword-argument]
        mic_graph.graph_plot_widget.setXRange(xmin, xmax, padding=0)
        process_btn.setEnabled(True)

    def play_microphone(self):
        mic_data = (
            self.view.measure_graphs_widget.microphone_channel_graph.original_data
        )
        if mic_data.is_empty() or mic_data.rate <= 0:
            return
        play_audio_data(mic_data.data, samplerate=mic_data.rate)

    def stop_playback(self):
        sd.stop()

    def _import_other_data(
        self, other_channels: list[ChannelExportPayload], import_range: tuple[int, int]
    ):
        other_data = MeasureReadyDataModel()
        checkboxes = self.view.measure_config_widget.data_selection_groupbox.importation_checkboxes

        # Loop through the list of typed payloads
        for channel_payload in other_channels:
            channel_type = channel_payload.channel_type

            cb = checkboxes.get(channel_type)
            if (
                channel_type != AppChannelTypeText.Microphone
                and cb
                and cb.checkState() == Qt.CheckState.Checked
            ):
                if other_data.is_empty():
                    other_data.data = np.array(channel_payload.y_data)
                    other_data.timestamps = channel_payload.x_data
                    other_data.import_range = import_range
                    other_data.rate = channel_payload.rate
                else:
                    other_data.data = np.vstack(
                        (other_data.data, channel_payload.y_data)
                    )

                other_data.loaded_channel_names.append(channel_type)

        other_graph: MeasureOtherDataChannelGraphWidget = (
            self.view.measure_graphs_widget.other_data_channel_graph
        )

        if not other_data.is_empty():
            other_graph.set_measure_data_and_plot(other_data)

            rate = other_graph.original_data.rate
            xmin = import_range[0] / rate
            xmax = (import_range[1] - 1) / rate

            other_graph.set_graph_limits(xmin=xmin, xmax=xmax)
            # pyrefly: ignore [bad-keyword-argument]
            other_graph.graph_plot_widget.setXRange(xmin, xmax, padding=0)
        else:
            # We already cleared the widget in receive_visualization_data,
            # but we wipe the local reference just in case.
            other_graph.graph_plot_widget.clear()
            other_graph.original_data = MeasureReadyDataModel()

    def _toggle_textgrid_display(self):
        """Toggles TextGrid display on graphs based on UI state and available data."""
        options_box = self.view.measure_config_widget.graph_options_groupbox
        mic_graph = self.view.measure_graphs_widget.microphone_channel_graph
        other_graph = self.view.measure_graphs_widget.other_data_channel_graph

        # Strictly check if the models exist AND are not empty
        # We assume original_data is set to None when cleared
        mic_valid = (
            mic_graph.original_data is not None
            and not mic_graph.original_data.is_empty()
        )
        other_valid = (
            other_graph.original_data is not None
            and not other_graph.original_data.is_empty()
        )

        # Reference graph selection
        reference_graph = (
            mic_graph if mic_valid else (other_graph if other_valid else None)
        )

        # Guard: If no valid data is loaded, stop here.
        # This prevents the DivisionByZero because rate is never accessed.
        if not reference_graph or not self.cached_textgrid_tier:
            mic_graph.unload_textgrid_tier_data_on_graph()
            other_graph.unload_textgrid_tier_data_on_graph()
            return

        # Calculation
        rate = reference_graph.original_data.rate
        import_range = reference_graph.original_data.import_range

        # Calculate time range
        time_range_in_seconds = (import_range[0] / rate, import_range[1] / rate)
        tier_data = self.cached_textgrid_tier.copy_from_range(time_range_in_seconds)

        # Apply to graphs
        graph_configs = [
            (options_box.checkbox_textgrid_mic.isChecked(), mic_graph, mic_valid),
            (options_box.checkbox_textgrid_other.isChecked(), other_graph, other_valid),
        ]

        for is_checked, graph, has_data in graph_configs:
            if is_checked and has_data:
                graph.load_textgrid_tier_data_on_graph(tier_data)
            else:
                graph.unload_textgrid_tier_data_on_graph()

    def _delete_all_measurements(self):
        """Cleans up the UI and memory when plotting fresh data."""
        self.measure_takes.clear()
        self._ui_lines.clear()
        self.view.table_widget.table_widget.setRowCount(0)

    def calculate_and_add_measurement(self, t_start: float, t_end: float, line1, line2):
        """Does the needed math and registers a new measurement"""
        graph_widget = self.view.measure_graphs_widget.other_data_channel_graph
        data_model: MeasureReadyDataModel = getattr(
            graph_widget, "original_data", MeasureReadyDataModel()
        )

        if not data_model:
            return

        line_color = USER_PREFS.measurements.measure_line_color
        line_width = USER_PREFS.measurements.measure_line_width

        line1.setPen(pg.mkPen(line_color, width=line_width, style=Qt.PenStyle.DashLine))
        line2.setPen(pg.mkPen(line_color, width=line_width, style=Qt.PenStyle.DashLine))

        decimals = USER_PREFS.measurements.rounding_decimals

        measure_take = MeasureTake(
            id=self._next_id,
            PositionClick1=round(t_start, decimals),
            PositionClick2=round(t_end, decimals),
            Duration=round(t_end - t_start, decimals),
            **extract_measurement_statistics(data_model, t_start, t_end),
        )

        self._ui_lines[measure_take.id] = (line1, line2)
        self._next_id += 1
        self.measure_takes.append(measure_take)
        self.view.table_widget.add_row(measure_take)

    def delete_measurement(self, real_id: int):
        measure = next((m for m in self.measure_takes if m.id == real_id), None)
        if measure:
            if real_id in self._ui_lines:
                l1, l2 = self._ui_lines.pop(real_id)
                graph_plot = self.view.measure_graphs_widget.other_data_channel_graph.graph_plot_widget
                graph_plot.removeItem(l1)
                graph_plot.removeItem(l2)

            self.measure_takes.remove(measure)

    def highlight_measurement(self, real_id: int):
        """Changes the color of the measure lines related to the measure take having the given id"""
        base_color = USER_PREFS.measurements.measure_line_color
        base_width = USER_PREFS.measurements.measure_line_width

        hi_color = USER_PREFS.measurements.highlight_line_color
        hi_width = USER_PREFS.measurements.highlight_line_width

        default_pen = pg.mkPen(base_color, width=base_width, style=Qt.PenStyle.DashLine)
        highlight_pen = pg.mkPen(hi_color, width=hi_width, style=Qt.PenStyle.DashLine)

        for m_id, (l1, l2) in self._ui_lines.items():
            if m_id == real_id:
                l1.setPen(highlight_pen)
                l2.setPen(highlight_pen)
            else:
                l1.setPen(default_pen)
                l2.setPen(default_pen)

    def zoom_measurement(self, real_id: int):
        """Zoom the graph on the range within the start and end positions of the measure with the given id"""
        if real_id in self._ui_lines:
            l1, l2 = self._ui_lines[real_id]
            self.view.measure_graphs_widget.other_data_channel_graph.graph_plot_widget.setXRange(
                l1.pos().x(),
                l2.pos().x(),
                padding=0,  # pyrefly: ignore [bad-keyword-argument]
            )

    def process_microphone_transformation(self):
        """Pulls audio, finds the active strategy, and executes the math dynamically."""

        mic_graph = self.view.measure_graphs_widget.microphone_channel_graph
        transform_graph = self.view.measure_graphs_widget.transformation_graph

        if mic_graph.original_data.is_empty():
            return

        # Clear the target graph
        transform_graph.graph_plot_widget.clear()

        active_strategy = None
        for radio_btn, strategy in self.strategy_map.items():
            if radio_btn.isChecked():
                active_strategy = strategy
                break

        if not active_strategy:
            return

        other_graph = self.view.measure_graphs_widget.other_data_channel_graph

        active_strategy.apply_transformation(
            mic_data=mic_graph.original_data,
            other_data=other_graph.original_data,
            target_graph=transform_graph,
        )

    def _trigger_save_csv(self):
        """Extracts UI table data (including user comments) and triggers CSV export."""
        table = self.view.table_widget.table_widget

        if table.rowCount() == 0:
            QMessageBox.warning(
                self.view, "Empty Table", "There are no measurements to save."
            )
            return

        source_file = "Unknown_Source"
        main_window = self.view.window()  # Reach up to the top-level MainWindow

        if hasattr(main_window, "file_loaded_name_label"):
            status_text = main_window.file_loaded_name_label.text()
            if '"' in status_text:
                # Extracts the filename between the quotes (e.g. File Loaded: "/path/to/loc1Pressionsetup1.mat")
                source_path = status_text.split('"')[1]
                source_file = os.path.basename(source_path)

        # Strip the extension (.mat) and append _measurements
        base_name = os.path.splitext(source_file)[0]
        default_name = f"{base_name}_measurements.csv"

        filename, _ = QFileDialog.getSaveFileName(
            self.view,
            "Save Measurements",
            default_name,
            filter="CSV Files (*.csv)",
        )

        if not filename:
            return
        if not filename.endswith(".csv"):
            filename += ".csv"

        headers = [
            (item.text() if (item := table.horizontalHeaderItem(i)) else f"Column_{i}")
            for i in range(table.columnCount())
        ]

        row_data = []

        # Extract Row Data (Directly from UI cells)
        for row_idx in range(table.rowCount()):
            row_vals = []
            for col_idx in range(table.columnCount()):
                item = table.item(row_idx, col_idx)
                row_vals.append(item.text() if item else "")
            row_data.append(row_vals)

        metadata = {
            "Source File": source_file,
            "Export Date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        # Execute Save
        try:
            # We now pass the metadata dictionary to the writer
            write_csv_file(filename, headers, row_data, metadata=metadata)
            QMessageBox.information(
                self.view, "Success", f"Table saved to:\n{os.path.basename(filename)}"
            )
        except Exception as e:
            QMessageBox.critical(
                self.view, "Save Error", f"Failed to save CSV.\n\nError: {str(e)}"
            )
