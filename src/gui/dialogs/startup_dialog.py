from __future__ import annotations
import os
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QFileDialog,
    QLineEdit,
)
from PySide6.QtCore import Qt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from utils.logic.files.file_handlers import BaseFileHandler
    from PySide6.QtWidgets import QWidget


class StartupDialog(QDialog):
    def __init__(
        self, file_handlers: list[BaseFileHandler], parent: QWidget | None = None
    ):
        super().__init__(parent)
        self.file_handlers = file_handlers
        self.selected_files: dict[BaseFileHandler, str] = {}

        # Track our dynamic UI elements
        self.line_edits: dict[BaseFileHandler, QLineEdit] = {}
        self.clear_buttons: dict[BaseFileHandler, QPushButton] = {}

        self.setWindowTitle("Workspace Setup")
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.CustomizeWindowHint
        )

        self.setStyleSheet("""
            QDialog {
                background-color: #FAFAFA;
            }
            QLabel {
                font-size: 13px;
                color: #333333;
            }
            QLabel#titleLabel {
                font-size: 18px;
                font-weight: bold;
                color: #111111;
            }
            QLabel#subtitleLabel {
                color: #666666;
                margin-bottom: 5px;
            }
            QLineEdit {
                padding: 6px;
                border: 1px solid #CCCCCC;
                border-radius: 4px;
                background-color: #FFFFFF;
                color: #333333;
                min-width: 280px;
            }
            QLineEdit[readOnly="true"] {
                background-color: #F5F5F5;
                color: #777777;
            }
            /* Standard Browse Button */
            QPushButton {
                padding: 6px 14px;
                background-color: #E0E0E0;
                border: 1px solid #CCCCCC;
                border-radius: 4px;
                font-weight: bold;
                color: #333333;
            }
            QPushButton:hover {
                background-color: #D6D6D6;
            }
            /* Primary Launch Button */
            QPushButton#primaryAction {
                background-color: #4A90E2;
                color: white;
                border: none;
            }
            QPushButton#primaryAction:hover {
                background-color: #357ABD;
            }
            /* Small Clear 'X' Button */
            QPushButton#clearBtn {
                padding: 6px;
                background-color: #F5F5F5;
                color: #999999;
            }
            QPushButton#clearBtn:hover {
                background-color: #FFEEEE;
                color: #FF3333;
                border-color: #FFAAAA;
            }
            QPushButton#clearBtn:disabled {
                background-color: #FAFAFA;
                color: #DDDDDD;
                border-color: #EEEEEE;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        self.main_layout.setContentsMargins(35, 25, 35, 25)
        self.main_layout.setSpacing(15)

        self.title_label = QLabel("AeroMask Workspace")
        self.title_label.setObjectName("titleLabel")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.subtitle_label = QLabel(
            "Select your data files to begin. You can always load more later."
        )
        self.subtitle_label.setObjectName("subtitleLabel")
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.main_layout.addWidget(self.title_label)
        self.main_layout.addWidget(self.subtitle_label)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #E0E0E0;")
        self.main_layout.addWidget(line)

        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(10)

        for row, handler in enumerate(self.file_handlers):
            # Column 0: Label
            lbl = QLabel(f"{handler.display_name}:")
            lbl.setStyleSheet("font-weight: bold;")

            # Column 1: Read-Only Text Box
            le = QLineEdit()
            le.setReadOnly(True)
            le.setPlaceholderText(f"No {handler.file_format.value} selected...")
            self.line_edits[handler] = le

            # Column 2: Browse Button
            btn = QPushButton("Browse...")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda checked=False, h=handler: self._prompt_file_selection(h)
            )

            # Column 3: Clear Button (New)
            clear_btn = QPushButton("✕")
            clear_btn.setObjectName("clearBtn")
            clear_btn.setFixedSize(28, 28)
            clear_btn.setToolTip("Clear selection")
            clear_btn.setEnabled(False)  # Disabled until a file is selected
            clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            clear_btn.clicked.connect(
                lambda checked=False, h=handler: self._clear_file_selection(h)
            )
            self.clear_buttons[handler] = clear_btn

            self.grid_layout.addWidget(lbl, row, 0)
            self.grid_layout.addWidget(le, row, 1)
            self.grid_layout.addWidget(btn, row, 2)
            self.grid_layout.addWidget(clear_btn, row, 3)  # Added to grid

        self.main_layout.addLayout(self.grid_layout)
        self.main_layout.addSpacing(15)

        self.control_layout = QHBoxLayout()

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)

        self.continue_btn = QPushButton("Do it later")
        self.continue_btn.setObjectName("primaryAction")
        self.continue_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.continue_btn.setDefault(True)
        self.continue_btn.clicked.connect(self.accept)

        self.control_layout.addStretch()
        self.control_layout.addWidget(self.cancel_btn)
        self.control_layout.addWidget(self.continue_btn)

        self.main_layout.addLayout(self.control_layout)

    def _prompt_file_selection(self, handler: BaseFileHandler):
        """Opens the OS dialog and stores the path mapped to the specific handler."""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            f"Select {handler.display_name}",
            filter=f"*{handler.file_format.value}",
        )
        if filename:
            self.selected_files[handler] = filename
            self._update_line_edit_ui(handler, filename)
            self._update_continue_button_state()

    def _clear_file_selection(self, handler: BaseFileHandler):
        """Removes the file from memory and resets the UI for that row."""
        if handler in self.selected_files:
            del self.selected_files[handler]

        self._update_line_edit_ui(handler, None)
        self._update_continue_button_state()

    def _update_line_edit_ui(self, handler: BaseFileHandler, path: str | None):
        """Updates the text box and clear button based on whether a file is loaded."""
        line_edit = self.line_edits[handler]
        clear_btn = self.clear_buttons[handler]

        if path:
            # File is selected: highlight blue and enable the clear button
            filename = os.path.basename(path)
            line_edit.setText(filename)
            line_edit.setStyleSheet(
                "background-color: #E8F4FD; color: #0055A4; border: 1px solid #4A90E2;"
            )
            clear_btn.setEnabled(True)
        else:
            # File is cleared: revert to default grayed-out state
            line_edit.clear()
            line_edit.setStyleSheet(
                "background-color: #F5F5F5; color: #777777; border: 1px solid #CCCCCC;"
            )
            clear_btn.setEnabled(False)

    def _update_continue_button_state(self):
        """Updates the main action text when the user adds or removes an item."""
        if self.selected_files:
            self.continue_btn.setText("Load Workspace")
        else:
            self.continue_btn.setText("Do it later")
