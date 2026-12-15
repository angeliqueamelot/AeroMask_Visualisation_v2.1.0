from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication, QMessageBox
import sys
import traceback

from gui.windows.main_window import MainWindow

# Keep your existing Qt attribute configurations
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeMenuBar)


def global_exception_handler(exc_type, exc_value, exc_traceback):
    """
    Catches any unhandled exceptions at the absolute top level of the application.
    Prevents silent crashes and provides the user with an actionable error report.
    """
    # Let standard KeyboardInterrupts (Ctrl+C in terminal) kill the app normally
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    # Format the full technical traceback
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
    tb_string = "".join(tb_lines)

    # Log to the terminal (helpful if you are running from a console)
    print("CRITICAL UNHANDLED EXCEPTION:", tb_string, file=sys.stderr)

    # Build the User-Friendly GUI Dialog
    error_msg = (
        "An unexpected internal error has occurred and the application was unable to process your request.\n\n"
        "Please contact one of the application maintainers"
        "and provide the detailed traceback below."
    )

    msg_box = QMessageBox()
    msg_box.setIcon(QMessageBox.Icon.Critical)
    msg_box.setWindowTitle("Fatal Application Error")
    msg_box.setText(error_msg)

    # Creates a "Show Details..." button for the technical traceback
    msg_box.setDetailedText(tb_string)

    msg_box.exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Reroute all uncaught Python crashes to our custom GUI popup
    sys.excepthook = global_exception_handler

    # Instantiate the architecture
    window = MainWindow()

    # Run the app loop
    window.show()
    sys.exit(app.exec())
