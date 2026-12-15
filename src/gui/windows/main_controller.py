from __future__ import annotations
from utils.config.user_preferences import USER_PREFS_RESULT
from utils.config.user_preferences import save_downsampling_mode_to_file
from utils.config.user_preferences import get_config_directory_path
from utils.config.user_preferences import get_config_file_path
from PySide6.QtCore import QCoreApplication
from utils.config.user_preferences import reset_config_to_defaults
import markdown
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
import tempfile

from pathlib import Path
import tomllib
from utils.logic.files.file_logic import write_wav_file
from utils.logic.files.file_logic import write_hdf5_mat
from utils.logic.files.file_logic import write_config_file
import sys
import os
from PySide6.QtWidgets import QFileDialog, QMessageBox, QDialog
from utils.enums.text_enum import AppFileFormat
from gui.dialogs.startup_dialog import StartupDialog

# Import the new polymorphic handlers
from utils.logic.files.file_handlers import (
    BaseFileHandler,
    MatFileHandler,
    TextGridFileHandler,
    ConfigFileHandler,
    SclFileHandler,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gui.windows.main_window import MainWindow


class MainController:
    def __init__(self, view: MainWindow):
        self.view = view

        # The order of this list dictates the Priority load sequence!
        self.file_handlers: list[BaseFileHandler] = [
            MatFileHandler(),
            TextGridFileHandler(),
            ConfigFileHandler(),
            SclFileHandler(),
        ]

        self._connect_signals()

    def _connect_signals(self):
        # We can map the top menus dynamically to the shared loader function!
        self.view.open_mat_action.triggered.connect(
            lambda: self._trigger_menu_load(AppFileFormat.Mat)
        )
        self.view.open_textgrid_action.triggered.connect(
            lambda: self._trigger_menu_load(AppFileFormat.TextGrid)
        )
        self.view.open_config_action.triggered.connect(
            lambda: self._trigger_menu_load(AppFileFormat.Config)
        )
        self.view.open_scl_action.triggered.connect(
            lambda: self._trigger_menu_load(AppFileFormat.Scl)
        )
        # Downsampling Selection
        self.view.action_subsample.triggered.connect(
            lambda checked=False: self._trigger_downsample_change("subsample")
        )
        self.view.action_mean.triggered.connect(
            lambda checked=False: self._trigger_downsample_change("mean")
        )
        self.view.action_peak.triggered.connect(
            lambda checked=False: self._trigger_downsample_change("peak")
        )

        # Files Save/Export
        self.view.save_config_action.triggered.connect(self._trigger_menu_save_config)
        self.view.export_submenu_as_wav.triggered.connect(self._trigger_export_wav)
        self.view.save_cut_mat_action.triggered.connect(self._trigger_save_cut_mat)

        # Preferences Files/Folders
        self.view.action_open_config_file.triggered.connect(self._open_config_file)
        self.view.action_open_config_dir.triggered.connect(self._open_config_directory)
        self.view.action_reset_config.triggered.connect(self._reset_config)

        # Help / About Menus
        self.view.action_view_help.triggered.connect(self._open_documentation)
        self.view.action_about_dev.triggered.connect(self._show_about_dialog)
        self.view.action_about_version.triggered.connect(self._show_version_info)

    def _get_app_version(self) -> str:
        """
        Safely navigates up to the project root to read the version from pyproject.toml.
        Fails gracefully to 'Unknown' if the file is missing (e.g., in a compiled build).
        """
        try:
            # Assuming this file is in src/gui/windows/main_controller.py
            # .parents[0] = windows, [1] = gui, [2] = src, [3] = root directory
            root_dir = Path(__file__).resolve().parents[3]
            toml_path = root_dir / "pyproject.toml"

            if toml_path.exists():
                with open(toml_path, "rb") as f:
                    data = tomllib.load(f)
                    # uv and standard PEP 621 store version under [project] -> version
                    return data.get("project", {}).get("version", "Unknown")
        except Exception as e:
            print(f"Could not read version: {e}")

        return "Unknown"

    def _show_version_info(self):
        """Displays the version popup."""
        version = self._get_app_version()
        QMessageBox.information(
            self.view, "App Version", f"Aeromask Visualization\n\nVersion: {version}"
        )

    def _trigger_export_wav(self):
        """Exports the active microphone graph data as a .wav file."""
        vis_controller = self.view.main_widget.visualization_widget.controller
        export_payload = vis_controller.export_current_view_state()

        # Guard: Ensure we actually have microphone data
        if not export_payload.mic_data:
            QMessageBox.warning(
                self.view,
                "No Microphone Data",
                "There is no active Microphone data on the graph to export.",
            )
            return

        source_file = "audio"
        if hasattr(self.view, "file_loaded_name_label"):
            status_text = self.view.file_loaded_name_label.text()
            if '"' in status_text:
                source_path = status_text.split('"')[1]
                source_file = os.path.basename(source_path)

        mic_x = export_payload.mic_data.x_data
        # Safely get start and end times from the cropped array
        t_start = mic_x[0] if mic_x.size > 0 else 0.0
        t_end = mic_x[-1] if mic_x.size > 0 else 0.0

        base_name = os.path.splitext(source_file)[0]
        # Formats the name: e.g., loc1Pressionsetup1_mic_1.2s-3.5s.wav
        default_name = (
            f"{base_name}_mic_{t_start:.1f}s-{t_end:.1f}s{AppFileFormat.Wav.value}"
        )

        # Prompt User
        filename, _ = QFileDialog.getSaveFileName(
            self.view,
            "Export as WAV",
            default_name,
            filter=f"Audio File (*{AppFileFormat.Wav.value})",
        )

        if not filename:
            return

        if not filename.endswith(AppFileFormat.Wav.value):
            filename += AppFileFormat.Wav.value

        try:
            write_wav_file(filename, export_payload.mic_data)
            QMessageBox.information(
                self.view, "Success", "WAV file exported successfully!"
            )
        except Exception as e:
            QMessageBox.critical(
                self.view, "Export Error", f"Failed to export WAV.\n\nError: {str(e)}"
            )

    def _trigger_save_cut_mat(self):
        """
        Saves all currently active graphs and their zoomed views into a new .mat file.
        WARNING: This does not save an offset of where the data was cut meaning the first data point will
        be at ~0.0s, while the name of the file will mark it by default, this make TextGrid files related to the source data useless. TextGrid could be remade, or an offset may be
        stored withing the metadata when writting the file
        """
        vis_controller = self.view.main_widget.visualization_widget.controller

        cut_model = vis_controller.export_cut_transformed_data()

        if not cut_model:
            QMessageBox.warning(
                self.view, "No Data", "There is no data on the graphs to save."
            )
            return

        source_file = "visualization"
        if hasattr(self.view, "file_loaded_name_label"):
            status_text = self.view.file_loaded_name_label.text()
            if '"' in status_text:
                source_path = status_text.split('"')[1]
                source_file = os.path.basename(source_path)

        # The export safely grabbed the range from the graphs and stored it in the model
        t_start = cut_model.metadata.get_range()[0, 0]
        t_end = cut_model.metadata.get_range()[0, 1]

        base_name = os.path.splitext(source_file)[0]
        # Formats the name dynamically: e.g., loc1Pressionsetup1_cut_1.2s-3.5s.mat
        default_name = (
            f"{base_name}_cut_{t_start:.1f}s-{t_end:.1f}s{AppFileFormat.Mat.value}"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self.view,
            "Save Cut MAT",
            default_name,
            filter=f"MATLAB Data (*{AppFileFormat.Mat.value})",
        )

        if not filename:
            return

        if not filename.endswith(AppFileFormat.Mat.value):
            filename += AppFileFormat.Mat.value

        try:
            # We pass the pure cut_model to the writer without modifying internal structure
            write_hdf5_mat(filename, cut_model)
            QMessageBox.information(
                self.view, "Success", "Cut MAT file saved successfully!"
            )
        except Exception as e:
            QMessageBox.critical(
                self.view, "Save Error", f"Failed to save MAT file.\n\nError: {str(e)}"
            )

    def handle_startup(self):
        """Passes the handlers to the Dialog and executes them upon checkout."""

        # Config Alerts
        self._check_config_state()

        dialog = StartupDialog(self.file_handlers, self.view)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            files_loaded = False

            for handler in self.file_handlers:
                path = dialog.selected_files.get(handler)
                if path and self._execute_file_load(handler, path):
                    files_loaded = True
                    if handler.file_format == AppFileFormat.Mat:
                        self.view.set_status_text(f'File Loaded: "{path}"')
                        self.view.main_widget.setDisabled(False)

            if not files_loaded and not dialog.selected_files:
                self._show_fallback_message()

        else:
            sys.exit(0)

    def _trigger_menu_load(self, file_format: AppFileFormat):
        """Triggered via the standard top file menus. Finds the matching handler dynamically."""
        handler = next(
            (h for h in self.file_handlers if h.file_format == file_format), None
        )
        if not handler:
            return

        filename, _ = QFileDialog.getOpenFileName(
            self.view,
            f"Select {handler.display_name}",
            filter=f"*{handler.file_format.value}",
        )

        if (
            filename
            and self._execute_file_load(handler, filename)
            and handler.file_format == AppFileFormat.Mat
        ):
            self.view.set_status_text(f'File Loaded: "{filename}"')
            self.view.main_widget.setDisabled(False)

    def _trigger_menu_save_config(self):
        """Saves the config using a pre-filled dynamic dialog and a gentle safety net."""

        # Extract the base filename dynamically
        source_file = ""
        if hasattr(self.view, "file_loaded_name_label"):
            status_text = self.view.file_loaded_name_label.text()
            if '"' in status_text:
                source_path = status_text.split('"')[1]
                source_file = os.path.basename(source_path)

        if source_file:
            base_name = os.path.splitext(source_file)[0]
            default_name = f"{base_name}_workspace{AppFileFormat.Config.value}"
        else:
            default_name = f"workspace{AppFileFormat.Config.value}"

        filename, _ = QFileDialog.getSaveFileName(
            self.view,
            "Save Configuration",
            default_name,
            filter=f"Workspace Config (*{AppFileFormat.Config.value})",
        )

        if not filename:
            return

        # Gentle Safety Net: If the user deleted the pre-filled extension, add it back.
        if not filename.endswith(AppFileFormat.Config.value):
            filename += AppFileFormat.Config.value

        try:
            config_model = self.view.main_widget.visualization_widget.config_widget.get_current_configuration_state()
            write_config_file(filename, config_model)

            QMessageBox.information(
                self.view, "Success", "Configuration saved successfully!"
            )

        except Exception as e:
            QMessageBox.critical(
                self.view,
                "Save Error",
                f"Failed to save the configuration.\n\nError: {str(e)}",
            )

    def _show_fallback_message(self):
        QMessageBox.information(
            self.view,
            "Workspace Empty",
            "No files were loaded.\n\nYou can load your files later at any time via the 'File' menu at the top left.",
        )

    def _execute_file_load(self, handler: BaseFileHandler, filepath: str) -> bool:
        """A single generic executor that works for every file type."""
        try:
            data = handler.read_data(filepath)
            handler.ingest_data(data, filepath, self.view.main_widget)
            return True
        except NotImplementedError:
            QMessageBox.information(
                self.view,
                "Coming Soon",
                f"{handler.display_name} loading is not fully implemented yet.",
            )
            return False
        except Exception as e:
            QMessageBox.critical(
                self.view,
                "File Load Error",
                f"Failed to read '{filepath}'.\n\nError: {str(e)}",
            )
            return False

    def _show_about_dialog(self):
        """Displays a native About dialog with developer info."""
        # Note: QMessageBox.about natively formats this to look like a standard OS About box
        QMessageBox.about(
            self.view,
            "About the Developer",
            "<h3>AeroMask Visualization</h3>"
            "<p>A scientific visualization and measurement tool for aerodynamic and acoustic data gathered with the AeroMask.</p>"
            "<p>Prototyped by <b>Angélique AMELOT</b></p>"
            "<p>Developed and enhanced in Python by <b>Aimeric LOUYS</b></p>",
        )

    def _trigger_downsample_change(self, mode: str):
        """Saves mode to preference file and fully cascades changes across the UI."""
        # Persistent state save
        save_downsampling_mode_to_file(mode)

        # Update via global coordinator method if available
        if hasattr(self.view.main_widget, "set_global_downsampling_mode"):
            self.view.main_widget.set_global_downsampling_mode(mode)

        # Fallback direct tree check if elements are deeply nested
        elif hasattr(self.view.main_widget, "measure_widget"):
            graphs_widget = self.view.main_widget.measure_widget.measure_graphs_widget
            if hasattr(graphs_widget, "set_downsampling_mode"):
                graphs_widget.set_downsampling_mode(mode)

    def _open_config_file(self):
        """Opens the TOML file in the OS's default text editor."""
        path = get_config_file_path()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_config_directory(self):
        """Opens the hidden .aeromask folder in Windows Explorer / Mac Finder."""
        path = get_config_directory_path()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _reset_config(self):
        """Prompts the user and resets the TOML file."""
        reply = QMessageBox.warning(
            self.view,
            "Reset Preferences",
            "This will overwrite all your custom colors and settings with the factory defaults.\n\n"
            "The application will close immediately to apply the changes. Are you sure?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            reset_config_to_defaults()
            QCoreApplication.quit()

    def _open_documentation(self):
        """Converts the README to styled HTML and opens it in the default web browser."""
        try:
            current_dir = Path(__file__).resolve().parent
            readme_path = None

            for _ in range(5):
                potential_path = current_dir / "README.md"
                if potential_path.exists():
                    readme_path = potential_path
                    break
                current_dir = current_dir.parent

            if not readme_path:
                QMessageBox.warning(
                    self.view, "Not Found", "The README.md file could not be located."
                )
                return

            with open(readme_path, "r", encoding="utf-8") as f:
                raw_md = f.read()

            html_body = markdown.markdown(
                raw_md, extensions=["fenced_code", "tables", "toc"]
            )

            styled_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <title>AeroMask Documentation</title>
                <style>
                    body {{
                        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
                        line-height: 1.6;
                        color: #333;
                        max-width: 850px;
                        margin: 40px auto;
                        padding: 0 20px;
                    }}
                    h1, h2, h3 {{ border-bottom: 1px solid #eaecef; padding-bottom: 0.3em; }}
                    pre {{ background-color: #f6f8fa; padding: 16px; border-radius: 6px; overflow: auto; }}
                    code {{ background-color: rgba(27,31,35,0.05); padding: 0.2em 0.4em; border-radius: 3px; font-family: monospace; }}
                    table {{ border-collapse: collapse; width: 100%; margin-bottom: 20px; }}
                    th, td {{ border: 1px solid #dfe2e5; padding: 6px 13px; }}
                    th {{ background-color: #f6f8fa; }}
                    blockquote {{ color: #6a737d; border-left: 0.25em solid #dfe2e5; padding: 0 1em; margin: 0; }}
                </style>
            </head>
            <body>
                {html_body}
            </body>
            </html>
            """

            temp_file = tempfile.NamedTemporaryFile(
                delete=False, suffix=".html", mode="w", encoding="utf-8"
            )
            temp_file.write(styled_html)
            temp_file.close()

            QDesktopServices.openUrl(QUrl.fromLocalFile(temp_file.name))

        except Exception as e:
            QMessageBox.critical(
                self.view, "Error", f"Could not render documentation:\n{e}"
            )

    def _check_config_state(self):
        """Alerts the user if the config file was updated or recovered during startup."""
        if USER_PREFS_RESULT.was_corrupted:
            QMessageBox.critical(
                self.view,
                "Configuration Error",
                "Your custom 'user_preferences.toml' file contained a syntax error...\n\n"
                f"Your broken file was backed up here:\n{USER_PREFS_RESULT.backup_path}",
            )
        elif USER_PREFS_RESULT.was_healed:
            QMessageBox.information(
                self.view,
                "App Updated",
                "New settings were added to your 'user_preferences.toml' file...",
            )
