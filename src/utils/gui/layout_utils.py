from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QLayout, QWidget


def add_widgets_to_layout(layout: QLayout, widgets_to_add: list[QWidget]):
    for widget_to_add in widgets_to_add:
        layout.addWidget(widget_to_add)


def add_widget_rows_to_formlayout(layout: QFormLayout, widgets_to_add: list[QWidget]):
    for widget_to_add in widgets_to_add:
        layout.addRow(widget_to_add)


def add_label_with_widget_rows_to_formlayout(
    layout: QFormLayout, label_and_widget_tuples: list[tuple[str, QWidget]]
):
    for label_and_widget_tuple in label_and_widget_tuples:
        label, widget = label_and_widget_tuple
        layout.addRow(label, widget)
