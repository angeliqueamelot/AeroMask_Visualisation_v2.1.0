from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMainWindow, QLabel
from utils.enums.text_enum import AppFileFormat, AppActionMenuText, AppMenuText
from gui.widgets.main_widget import MainWidget
from gui.windows.main_controller import MainController
from utils.config.user_preferences import USER_PREFS


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Aeromask Visualization")

        # Layout Setup
        self.main_widget = MainWidget()
        self.main_widget.setDisabled(True)
        self.setCentralWidget(self.main_widget)

        # UI Setup
        self.file_loaded_name_label = QLabel(parent=self, text="No File Loaded")
        self.statusBar().addWidget(self.file_loaded_name_label)

        self.__init_menu_bar()

        # Attach the Brain
        self.controller = MainController(view=self)
        self.controller.handle_startup()

    def __init_menu_bar(self):
        self.menu_bar = self.menuBar()
        self.file_menu = self.menu_bar.addMenu(AppMenuText.File)
        self.preferences_menu = self.menu_bar.addMenu("Preferences")

        # File -> Open Submenu
        self.open_submenu = self.file_menu.addMenu(AppMenuText.Open)

        # File -> Open Actions
        self.open_mat_action = self.open_submenu.addAction(
            f"{AppMenuText.Open} {AppFileFormat.Mat}"
        )
        self.open_textgrid_action = self.open_submenu.addAction(
            f"{AppMenuText.Open} {AppFileFormat.TextGrid}"
        )
        self.open_config_action = self.open_submenu.addAction(
            f"{AppMenuText.Open} {AppFileFormat.Config}"
        )
        self.open_scl_action = self.open_submenu.addAction(
            f"{AppMenuText.Open} {AppFileFormat.Scl}"
        )

        # File -> Export Submenu
        self.export_submenu = self.file_menu.addMenu(AppMenuText.ExportAs)
        self.export_submenu_as_wav = self.export_submenu.addAction(
            AppActionMenuText.ExportAsWav
        )

        # File -> Save Submenu
        self.save_submenu = self.file_menu.addMenu(AppMenuText.SaveAs)
        self.save_config_action = self.save_submenu.addAction(
            f"{AppActionMenuText.SaveNewConfig}"
        )
        self.save_cut_mat_action = self.save_submenu.addAction(
            f"{AppActionMenuText.SaveCutMat}"
        )

        # Preferences -> Graphs
        self.graphs_menu = self.preferences_menu.addMenu("Graphs")
        self.downsample_submenu = self.graphs_menu.addMenu("Downsampling Method")

        self.downsample_group = QActionGroup(self)
        self.downsample_group.setExclusive(True)

        self.action_subsample = self.downsample_submenu.addAction("Subsample (Fastest)")
        self.action_subsample.setCheckable(True)
        self.downsample_group.addAction(self.action_subsample)

        self.action_mean = self.downsample_submenu.addAction("Mean (Averaged)")
        self.action_mean.setCheckable(True)
        self.downsample_group.addAction(self.action_mean)

        self.action_peak = self.downsample_submenu.addAction(
            "Peak (Preserves Extremes)"
        )
        self.action_peak.setCheckable(True)
        self.downsample_group.addAction(self.action_peak)

        # Set initial downsample state from config
        saved_mode = USER_PREFS.graphs.default_downsampling_mode
        if saved_mode == "mean":
            self.action_mean.setChecked(True)
        elif saved_mode == "peak":
            self.action_peak.setChecked(True)
        else:
            self.action_subsample.setChecked(True)

        # Preferences -> Config Actions
        self.preferences_menu.addSeparator()
        self.action_open_config_file = self.preferences_menu.addAction(
            "Edit Preferences File..."
        )
        self.action_open_config_dir = self.preferences_menu.addAction(
            "Open Preferences Folder..."
        )
        self.action_reset_config = self.preferences_menu.addAction(
            "Reset Preferences to Default"
        )

        # Help / About
        self.help_menu = self.menu_bar.addMenu("Help")
        self.action_view_help = self.help_menu.addAction("User Guide")

        self.about_menu = self.menu_bar.addMenu("About")
        self.action_about_dev = self.about_menu.addAction("About the Developer")
        self.action_about_version = self.about_menu.addAction("Version")

    def set_status_text(self, text: str):
        """A simple public method for the controller to update the UI."""
        self.file_loaded_name_label.setText(text)
