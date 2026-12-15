from PySide6.QtWidgets import QWidget


# def set_widgets_disabled(widgets: list[QWidget]):
#     for widget in widgets:
#         widget.setDisabled(True)


def set_widgets_enabled(widgets: list[QWidget], enabled: bool):
    for widget in widgets:
        widget.setEnabled(enabled)
