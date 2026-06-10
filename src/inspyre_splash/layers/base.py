"""Base splash layer behavior."""

from PySide6.QtWidgets import QWidget


class Layer:
    """Base class for splash layers."""

    widget: QWidget | None

    def __init__(self) -> None:
        self.widget = None

    def attach(self, parent: QWidget) -> None:
        """Attach the layer to the splash parent."""
        self.widget = QWidget(parent)

    def show(self) -> None:
        """Show the layer widget."""
        if self.widget is not None:
            self.widget.show()

    def hide(self) -> None:
        """Hide the layer widget."""
        if self.widget is not None:
            self.widget.hide()

    def stop(self) -> None:
        """Stop any layer activity and hide the layer."""
        self.hide()

    def interrupt(self) -> None:
        """Alias for stop, useful when treating all layers uniformly."""
        self.stop()

    def raise_(self) -> None:
        """Raise the layer above sibling layers."""
        if self.widget is not None:
            self.widget.raise_()

    def lower(self) -> None:
        """Lower the layer below sibling layers."""
        if self.widget is not None:
            self.widget.lower()

    def resize(self, parent_width: int, parent_height: int) -> None:
        """Resize or reposition the layer for the splash dimensions."""
        if self.widget is not None:
            self.widget.resize(parent_width, parent_height)

