"""Shared helpers for splash layers."""

from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

Position = Literal['center', 'top', 'bottom']
TextPosition = Literal['center', 'bottom']


def make_transparent(widget: QWidget) -> None:
    """Prepare a widget to preserve transparent splash backgrounds."""
    # Qt child widgets can otherwise paint an opaque platform background.
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
    widget.setStyleSheet('background: transparent;')


def move_to_position(
    widget: QWidget,
    parent_width: int,
    parent_height: int,
    position: Position,
    x_offset: int,
    y_offset: int,
) -> None:
    """Move a widget to a named vertical position within its parent."""
    x = (parent_width - widget.width()) // 2
    if position == 'top':
        y = 0
    elif position == 'bottom':
        y = parent_height - widget.height()
    else:
        y = (parent_height - widget.height()) // 2
    widget.move(x + x_offset, y + y_offset)


def scaled_image_size(
    source_width: int,
    source_height: int,
    parent_width: int,
    parent_height: int,
    scale: float,
    fit_to_parent: bool,
) -> tuple[int, int]:
    """Return the scaled image size, optionally constrained to the parent."""
    width = max(1, int(source_width * scale))
    height = max(1, int(source_height * scale))
    if not fit_to_parent or width <= parent_width and height <= parent_height:
        return width, height

    fit_ratio = min(parent_width / width, parent_height / height)
    return max(1, int(width * fit_ratio)), max(1, int(height * fit_ratio))

