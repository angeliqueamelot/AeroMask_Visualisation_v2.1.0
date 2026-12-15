from PySide6.QtWidgets import QGroupBox


def set_groupbox_title_in_bold(group_box: QGroupBox):
    group_box.setStyleSheet("QGroupBox { font-weight: bold; }")


def set_groupboxes_title_in_bold(group_boxes: list[QGroupBox]):
    for group_box in group_boxes:
        group_box.setStyleSheet("QGroupBox { font-weight: bold; }")
