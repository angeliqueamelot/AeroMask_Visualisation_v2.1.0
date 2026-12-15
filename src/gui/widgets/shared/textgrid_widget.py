"""While only used in the Visualization tab so far this file could somewhat be used elsewhere too"""

from PySide6.QtWidgets import QListWidgetItem
from PySide6.QtCore import Signal
import os
from utils.models.data_model import TextGridTierDataModel
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QListWidget
from utils.gui.layout_utils import add_widget_rows_to_formlayout
from utils.enums.text_enum import AppLabelText
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
)


class TextGridListWidget(QListWidget):
    def __init__(self):
        super().__init__()

        # Apply stylesheet to draw the horizontal lines and fix spacing
        self.setStyleSheet("""
            QListWidget::item {
                border-bottom: 1px solid lightgray;
                padding: 4px; /* Adds breathing room so text doesn't touch the line */
            }

            /* Optional: Removes the line under the very last item for a cleaner look */
            QListWidget::item:last {
                border-bottom: none;
            }

            /* Ensures the selection highlight still looks good with the borders */
            QListWidget::item:selected {
                background-color: #cce8ff; /* Light blue highlight */
                color: black;
                border-bottom: 1px solid #99d1ff;
            }
        """)

    def load_textgrid_data(self, textgrid_tier_data: TextGridTierDataModel):
        self.clear()
        for item in textgrid_tier_data.items:
            list_item = QListWidgetItem(item.text)

            # Store them in separate roles so PySide6 doesn't choke on a tuple
            list_item.setData(Qt.ItemDataRole.UserRole, item.xmin)
            list_item.setData(Qt.ItemDataRole.UserRole + 1, item.xmax)

            self.addItem(list_item)


class TextGridWidget(QGroupBox):
    tier_range_selected = Signal(float, float)

    def __init__(self):
        super().__init__()

        # Main layout
        self.main_layout = QFormLayout(self)
        self.main_layout.setHorizontalSizeConstraint(
            QLayout.SizeConstraint.SetFixedSize
        )

        # Title
        self.title_label = AppLabelText.TextGridTitle.to_bold_qlabel()
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # Label
        self.tier_label = AppLabelText.TextGridContentIndication.to_bold_qlabel()
        # self.zoom_tip_label = QLabel("Tip: Double click to zoom")
        self.file_loaded_label = QLabel(AppLabelText.TextGridNoFileLoaded)
        self.file_loaded_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Plain Text
        self.textgrid_list_widget = TextGridListWidget()

        # TextGrid
        self.textgrid_tier_data: TextGridTierDataModel | None = None

        add_widget_rows_to_formlayout(
            self.main_layout,
            [
                self.title_label,
                self.tier_label,
                self.textgrid_list_widget,
                self.file_loaded_label,
            ],
        )
        self.textgrid_list_widget.itemDoubleClicked.connect(self._on_item_interacted)
        self.textgrid_list_widget.itemClicked.connect(self._on_item_interacted)

    def _on_item_interacted(self, item: QListWidgetItem):
        """Catches the UI click/double-click, extracts the split data, and broadcasts it."""
        # Retrieve the explicitly separated values
        xmin = item.data(Qt.ItemDataRole.UserRole)
        xmax = item.data(Qt.ItemDataRole.UserRole + 1)

        # Safety check to ensure data actually exists before emitting
        if xmin is not None and xmax is not None:
            self.tier_range_selected.emit(float(xmin), float(xmax))

    def set_file_loaded_label(self, filename: str):
        self.file_loaded_label.setText(f'"{filename.split(os.path.sep)[-1]}"')

    def load_textgrid_data_on_list(self):
        if self.textgrid_tier_data:
            self.textgrid_list_widget.load_textgrid_data(self.textgrid_tier_data)

    def unload_textgrid_data_on_list(self):
        self.textgrid_list_widget.clear()

    def set_textgrid_tier_data(self, textgrid_tier_data: TextGridTierDataModel):
        self.textgrid_tier_data = textgrid_tier_data
        self.load_textgrid_data_on_list()
