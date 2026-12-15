from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTableWidget,
    QPushButton,
    QTableWidgetItem,
)
from PySide6.QtCore import Qt, Signal
from utils.gui.layout_utils import add_widgets_to_layout
from utils.enums.text_enum import AppButtonText
from utils.models.data_model import MeasureTake


class MeasureTableWidget(QWidget):
    # Signals for Controller to catch
    measure_deleted = Signal(int)
    measure_highlighted = Signal(int)
    measure_zoomed = Signal(int)
    save_requested = Signal()

    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout(self)

        # Single source of truth for headers and their formatting
        def format_float(val):
            return str(round(val, 3)) if val is not None else "Unknown"

        self.column_mapping = {
            "Start": lambda m: format_float(m.PositionClick1),
            "End": lambda m: format_float(m.PositionClick2),
            "Duration": lambda m: format_float(m.Duration),
            "PIO Max": lambda m: format_float(m.PioMax),
            "PIO Pos Max": lambda m: format_float(m.PioPosMax),
            "DAN Max": lambda m: format_float(m.DANMax),
            "DAN Min": lambda m: format_float(m.DANMin),
            "DAN Mean": lambda m: format_float(m.DANMean),
            "DAB Max": lambda m: format_float(m.DABMax),
            "DAB Min": lambda m: format_float(m.DABMin),
            "DAB Mean": lambda m: format_float(m.DABMean),
        }

        headers = list(self.column_mapping.keys()) + ["Comment"]

        self.table_widget = QTableWidget(columnCount=len(headers))
        self.table_widget.setHorizontalHeaderLabels(headers)
        self.table_widget.setAlternatingRowColors(True)
        # Makes the comment columns bigger, better for writing
        self.table_widget.horizontalHeader().setStretchLastSection(True)

        self.save_table_push_button = QPushButton(AppButtonText.SaveTable)
        add_widgets_to_layout(
            self.main_layout, [self.table_widget, self.save_table_push_button]
        )
        self.save_table_push_button.clicked.connect(self.save_requested.emit)

        # Internal Connections
        self.table_widget.cellClicked.connect(self._on_cell_clicked)
        self.table_widget.verticalHeader().sectionDoubleClicked.connect(
            self._on_row_double_clicked
        )

        # Listen for clicks on the row numbers (vertical header)
        self.table_widget.verticalHeader().sectionClicked.connect(
            self._on_row_header_clicked
        )

    def add_row(self, measure_take: MeasureTake):
        row_idx = self.table_widget.rowCount()
        self.table_widget.insertRow(row_idx)

        for col_idx, formatter in enumerate(self.column_mapping.values()):
            display_text = formatter(measure_take)
            item = QTableWidgetItem(display_text)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            # IMPLANT UNIQUE ID IN COLUMN 0
            # We hide the unique backend ID inside the visual cell
            if col_idx == 0:
                item.setData(Qt.ItemDataRole.UserRole, measure_take.id)

            self.table_widget.setItem(row_idx, col_idx, item)

        comment_col_idx = len(self.column_mapping)
        comment_item = QTableWidgetItem("")  # Empty by default
        self.table_widget.setItem(row_idx, comment_col_idx, comment_item)

    def _on_cell_clicked(self, row, col):
        item = self.table_widget.item(row, 0)
        if item:
            self.measure_highlighted.emit(item.data(Qt.ItemDataRole.UserRole))

    def _on_row_header_clicked(self, logical_index: int):
        """Extracts the ID when the whole row is selected via the header."""
        item = self.table_widget.item(logical_index, 0)
        if item:
            self.measure_highlighted.emit(item.data(Qt.ItemDataRole.UserRole))

    def _on_row_double_clicked(self, row):
        item = self.table_widget.item(row, 0)
        if item:
            self.measure_zoomed.emit(item.data(Qt.ItemDataRole.UserRole))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            current_row = self.table_widget.currentRow()
            if current_row != -1:
                item = self.table_widget.item(current_row, 0)
                if item:
                    real_id = item.data(Qt.ItemDataRole.UserRole)
                    self.measure_deleted.emit(real_id)
                    self.table_widget.removeRow(current_row)
            event.accept()
        else:
            super().keyPressEvent(event)
