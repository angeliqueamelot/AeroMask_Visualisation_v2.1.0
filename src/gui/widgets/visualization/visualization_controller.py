from __future__ import annotations
from utils.models.data_model import RawAcquisitionMetaDataModel
from utils.models.data_model import WorkspaceConfigModel
from utils.models.data_model import SclCalibrationDataModel
from utils.enums.text_enum import AppTextGridTier
import uuid
from utils.models.data_model import BaseChannelConfigPayload
from typing import TYPE_CHECKING
import numpy as np
import sounddevice as sd
from PySide6.QtWidgets import QMessageBox

from gui.widgets.visualization.visualization_graphs import ChannelGraphWidget
from utils.models.data_model import VisualizationExportPayload
from utils.models.data_model import ChannelExportPayload
from utils.models.data_model import (
    ChannelReadyAcquisitionDataModel,
    RawAcquisitionDataModel,
    RawTextGridDataModel,
)
from utils.enums.text_enum import AppChannelTypeText

# Note: Gives perfect IDE autocompletion without causing circular imports
if TYPE_CHECKING:
    from gui.widgets.visualization.visualization_widget import VisualizationWidget


class VisualizationController:
    def __init__(self, view: VisualizationWidget):
        self.view: VisualizationWidget = view
        self.raw_data_store: RawAcquisitionDataModel | None = None
        self.textgrid_data_store: RawTextGridDataModel | None = None

        self.reset_current_dataset_id()

        self._connect_signals()

    def _connect_signals(self):
        self.view.config_widget.channel_config_updated.connect(
            self.process_config_change
        )
        self.view.config_widget.textgrid_display_toggled.connect(
            self.toggle_textgrid_display
        )
        self.view.textgrid_widget.tier_range_selected.connect(
            self.zoom_to_textgrid_range
        )

        self.view.graphs_widget.play_push_button.pressed.connect(self.play_microphone)
        self.view.graphs_widget.stop_push_button.pressed.connect(self.stop_playback)

    def reset_current_dataset_id(self):
        self._current_dataset_id = uuid.uuid4().hex

    def get_current_dataset_id(self):
        return self._current_dataset_id

    def ingest_acquisition_data(self, raw_data: RawAcquisitionDataModel):
        self.reset_current_dataset_id()

        self.raw_data_store = raw_data
        raw_channel_ids = raw_data.metadata.get_channel_ids()
        nb_channels = len(raw_channel_ids)

        self.view.graphs_widget.set_nb_channels(nb_channels)
        channel_ids = []

        for i in range(nb_channels):
            rate = int(raw_data.metadata.get_rate()[0, 0])
            data = raw_data.get_data()[:, i]
            data_length = data.size
            timestamps = np.linspace(0, data_length / rate, data_length, endpoint=False)
            channel_id = int(raw_channel_ids[i, 0])

            channel_ready_data = ChannelReadyAcquisitionDataModel(
                data=data, channel_id=channel_id, timestamps=timestamps, rate=rate
            )

            graph = self.view.graphs_widget.channel_graph_widgets_list[i]
            graph.set_channel_data_and_plot(channel_ready_data)

            # Stop playback if graph finishes its animation, set here for convenience
            graph.parsing_animation.finished.connect(self.stop_playback)

            channel_ids.append(str(channel_id))

        # Update config dropdowns
        self.view.config_widget.populate_available_channels(channel_ids)

    def ingest_scl_data(self, scl_data: SclCalibrationDataModel):
        """Receives parsed SCL data and updates the DAB and DAN configuration UI."""
        self.view.config_widget.apply_scl_calibration(scl_data)

    def ingest_config_data(self, config_model: WorkspaceConfigModel):
        """Receives a validated Config model and updates the configuration UI."""
        self.view.config_widget.apply_configuration_state(config_model)

    def process_config_change(
        self, channel_type: AppChannelTypeText, state: BaseChannelConfigPayload
    ):
        self.reset_current_dataset_id()

        assigned_id = state.assigned_id

        old_graph: ChannelGraphWidget | None = next(
            (
                g
                for g in self.view.graphs_widget.channel_graph_widgets_list
                if g.channel_type == channel_type
            ),
            None,
        )

        if old_graph and str(old_graph.channel_id) != str(assigned_id):
            old_graph.set_channel_type(None)  # Strip the identity
            old_graph.reset_y_data_to_original_data()  # Remove transformations
            old_graph.unload_textgrid_tier_data_on_graph()  # Remove tier lines if active

        if str(assigned_id) == "None" or not assigned_id:
            return

        graph = self.view.graphs_widget.get_channel_graph_by_id(assigned_id)
        if not graph:
            return

        graph.set_channel_type(channel_type)

        original_y = graph.get_original_y_data_copy()

        graph.reset_y_data_to_original_data()  # Ensure x-axis and limits are stable

        transformed_y = state.apply_transform(
            original_y, rate=graph.original_data.rate, channel_type=channel_type
        )

        # Dirty toggle which has been made so to save time but could be improved with events in mind
        if hasattr(self, "textgrid_tier_data"):
            config_widget = self.view.config_widget._channel_config_widgets.get(
                channel_type
            )

            # If the user has the checkbox ticked, load the lines. Otherwise, make sure they are removed.
            if config_widget and config_widget.textgrid_display_checkbox.isChecked():
                graph.load_textgrid_tier_data_on_graph(self.textgrid_tier_data)
            else:
                graph.unload_textgrid_tier_data_on_graph()

        graph.graph_y_data = transformed_y

    def ingest_textgrid_data(self, textgrid_data: RawTextGridDataModel):
        self.textgrid_data_store = textgrid_data
        textgrid_tier = textgrid_data.get_tier_by_name(AppTextGridTier.graph_tier)
        list_tier = textgrid_data.get_tier_by_name(AppTextGridTier.list_tier)
        tiers = self.textgrid_data_store.tiers
        fallback_message_start = f"the expected tiers with names '{AppTextGridTier.graph_tier}' and '{AppTextGridTier.list_tier}' were not found in the file.\n\n"
        if textgrid_tier and list_tier:
            self.view.textgrid_widget.set_textgrid_tier_data(list_tier)
            self.view.config_widget.enable_textgrid_checkboxes(True)
            self.textgrid_tier_data = textgrid_tier  # Store for later graph assignment
        elif len(tiers) > 1:
            self.view.textgrid_widget.set_textgrid_tier_data(tiers[1])
            self.view.config_widget.enable_textgrid_checkboxes(True)
            self.textgrid_tier_data = tiers[0]
            QMessageBox.information(
                self.view,
                "Format Mismatch",
                fallback_message_start
                + "The application has automatically assigned the available tiers to the Graph and List based on their order.",
            )
        elif len(tiers) == 1:
            self.view.textgrid_widget.set_textgrid_tier_data(tiers[0])
            self.textgrid_tier_data = tiers[0]
            self.view.config_widget.enable_textgrid_checkboxes(True)
            QMessageBox.information(
                self.view,
                "Format Mismatch",
                fallback_message_start
                + "The application has automatically assigned the only available tier to the Graph and List.",
            )
        else:
            QMessageBox.warning(
                self.view,
                "Empty Annotations",
                "The loaded TextGrid file parsed successfully, but it does not contain any tiers.",
            )
            return

    def toggle_textgrid_display(
        self, channel_type: AppChannelTypeText, is_checked: bool
    ):
        target_graph = next(
            (
                graph
                for graph in self.view.graphs_widget.channel_graph_widgets_list
                if graph.channel_type == channel_type
            ),
            None,
        )

        if target_graph and hasattr(self, "textgrid_tier_data"):
            if is_checked:
                target_graph.load_textgrid_tier_data_on_graph(self.textgrid_tier_data)
            else:
                target_graph.unload_textgrid_tier_data_on_graph()

    def display_textgird_on_target_graph(
        self, target_graph: ChannelGraphWidget | None, toggle: bool
    ):
        if target_graph and hasattr(self, "textgrid_tier_data"):
            if toggle:
                target_graph.load_textgrid_tier_data_on_graph(self.textgrid_tier_data)
            else:
                target_graph.unload_textgrid_tier_data_on_graph()

    def zoom_to_textgrid_range(self, xmin: float, xmax: float):
        graphs = self.view.graphs_widget.channel_graph_widgets_list
        if graphs:
            # pyrefly: ignore [bad-keyword-argument]
            graphs[0].graph_plot_widget.setXRange(xmin, xmax, padding=0)

    def play_microphone(self):
        mic_graph = next(
            (
                g
                for g in self.view.graphs_widget.channel_graph_widgets_list
                if g.channel_type == AppChannelTypeText.Microphone
            ),
            None,
        )

        if mic_graph:
            mic_graph.play_graph_data_as_sound()
        else:
            QMessageBox.warning(
                self.view,
                "Channel Assignment",
                "The {AppChannelTypeText.Microphone} channel must be assigned in the {AppLabelText.ConfigTitle} first.",
            )

    def stop_playback(self):
        sd.stop()
        for graph in self.view.graphs_widget.channel_graph_widgets_list:
            graph.stop_any_graph_data_read_as_sound_and_animation()

    def export_current_view_state(self) -> VisualizationExportPayload:
        """Packages the current active graphs into a strictly typed payload."""
        export_payload = VisualizationExportPayload(
            textgrid_tier=getattr(self, "textgrid_tier_data", None),
            mic_data=None,
            other_channels=[],
            dataset_id=self.get_current_dataset_id(),
        )

        for graph in self.view.graphs_widget.channel_graph_widgets_list:
            channel_type = graph.channel_type
            if not channel_type or not hasattr(graph, "original_data"):
                continue

            channel_data = ChannelExportPayload(
                channel_type=channel_type,
                y_data=graph.get_y_data_copy(),
                x_data=graph.get_x_data_copy(),
                original_y=graph.get_original_y_data_copy(),
                original_x=graph.get_original_x_data_copy(),
                rate=graph.original_data.rate,
                import_range=graph.closest_axes_data_array_range_from_graph_viewbox(),
            )

            if channel_type == AppChannelTypeText.Microphone:
                export_payload.mic_data = channel_data
            else:
                export_payload.other_channels.append(channel_data)

        return export_payload

    def export_cut_transformed_data(self) -> RawAcquisitionDataModel | None:
        """Slices the CURRENT UI graphs (transformed data) based on the zoom window for all channels."""
        graphs = self.view.graphs_widget.channel_graph_widgets_list
        if not graphs or not hasattr(graphs[0], "original_data"):
            return None

        # Get exact slice indices from the viewbox of the first graph
        start_idx, end_idx = graphs[
            0
        ].closest_axes_data_array_range_from_graph_viewbox()

        # Clamp indices to ensure we don't go out of bounds
        max_len = graphs[0].original_data.data.size
        start_idx = max(0, start_idx)
        end_idx = min(max_len, end_idx)

        if start_idx >= end_idx:
            return None

        # Extract the CURRENT Y data (with filters/calibrations applied!)
        cut_y_list = []
        channel_ids = []

        for graph in graphs:
            # Pulls the currently active Y data, maintaining any transformations applied
            cut_y = graph.get_y_data_copy_from_range(start_idx, end_idx)
            cut_y_list.append(cut_y)
            # Retain original channel IDs for the metadata
            channel_ids.append([float(graph.channel_id)])

        # Stack vertically/column-wise to create a (Samples x Channels) matrix
        cut_data = np.column_stack(cut_y_list)

        # Extract Timestamps
        cut_timestamps = graphs[0].get_x_data_copy_from_range(start_idx, end_idx)
        if cut_timestamps.ndim == 1:
            cut_timestamps = cut_timestamps[:, np.newaxis]

        # Build Metadata exactly as the writer/reader expects
        new_range = np.array(
            [[cut_timestamps[0, 0], cut_timestamps[-1, 0]]], dtype=np.float64
        )
        rate = np.array([[float(graphs[0].original_data.rate)]], dtype=np.float64)
        ch_ids_array = np.array(channel_ids, dtype=np.float64)

        new_metadata = RawAcquisitionMetaDataModel(
            channel_ids=ch_ids_array, range=new_range, rate=rate
        )

        return RawAcquisitionDataModel(
            data=cut_data, metadata=new_metadata, timestamps=cut_timestamps
        )
