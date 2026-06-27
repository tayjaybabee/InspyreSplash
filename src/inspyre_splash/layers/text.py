"""Animated text sequence layers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QLabel, QWidget

from inspyre_splash.fonts import build_font
from inspyre_splash.layers._utils import TextPosition, make_transparent
from inspyre_splash.layers.base import Layer


class TextSequenceLayer(Layer):
    """A text layer that plays effect-driven entries in sequence."""

    def __init__(
        self,
        *,
        entries: list[tuple[str, object]],
        font_family: str = 'Segoe UI',
        custom_font_path: str | Path | None = None,
        font_size: int = 32,
        color: str = '#ffffff',
        weight: int = 400,
        position: TextPosition = 'center',
        x: int | None = None,
        y: int | None = None,
        x_offset: int = 0,
        y_offset: int = 0,
        background_color: str | None = None,
        background_opacity: float = 1.0,
        shadow_color: str | None = None,
        shadow_opacity: float = 0.65,
        shadow_x_offset: int = 3,
        shadow_y_offset: int = 3,
        repeat: bool = False,
        loops: int | None = 1,
    ) -> None:
        super().__init__()
        self.entries = entries
        self.font_family = font_family
        self.custom_font_path = custom_font_path
        self.font_size = font_size
        self.color = QColor(color)
        self.weight = weight
        self.position = position
        self.x = x
        self.y = y
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.background_color = QColor(background_color) if background_color is not None else None
        self.background_opacity = background_opacity
        if self.background_color is not None and not self.background_color.isValid():
            msg = f'Invalid background_color: {background_color!r}.'
            raise ValueError(msg)
        self.shadow_color = QColor(shadow_color) if shadow_color is not None else None
        self.shadow_opacity = shadow_opacity
        self.shadow_x_offset = shadow_x_offset
        self.shadow_y_offset = shadow_y_offset
        if self.shadow_color is not None and not self.shadow_color.isValid():
            msg = f'Invalid shadow_color: {shadow_color!r}.'
            raise ValueError(msg)
        self.repeat = repeat
        self.loops = None if repeat and loops == 1 else loops
        if self.loops is not None and self.loops < 1:
            msg = 'loops must be None or a positive integer.'
            raise ValueError(msg)
        if not 0.0 <= self.background_opacity <= 1.0:
            msg = 'background_opacity must be between 0.0 and 1.0.'
            raise ValueError(msg)
        if not 0.0 <= self.shadow_opacity <= 1.0:
            msg = 'shadow_opacity must be between 0.0 and 1.0.'
            raise ValueError(msg)

        self.label: QLabel | None = None
        self.font = None
        self.current_index = 0
        self._completed_loops = 0
        self._playing = False
        self._active_effect: object | None = None

    def attach(self, parent: QWidget) -> None:
        """Create the text host and its primary label."""
        host = QWidget(parent)
        make_transparent(host)
        host.resize(parent.size())
        self.widget = host

        self.font = build_font(
            font_family=self.font_family,
            custom_font_path=self.custom_font_path,
            font_size=self.font_size,
            weight=self.weight,
        )

        self.label = self.create_text_label(host)
        self.label.hide()

    def add_entry(self, text: str, effect: object, *, play: bool = False) -> None:
        """Add a new entry to the sequence.

        Pass ``play=True`` to start the newly added entry when the sequence is
        idle. If the sequence is already playing, the entry is picked up when
        the current effect finishes.
        """
        self.entries.append((text, effect))
        if play:
            self.play_entry(len(self.entries) - 1)

    def play_entry(self, index: int) -> None:
        """Play a queued entry, or let the active sequence reach it naturally."""
        if index < 0 or index >= len(self.entries):
            raise IndexError(index)
        if self._playing:
            return
        if self.widget is None:
            return
        self.current_index = index
        self._completed_loops = 0
        self._playing = True
        self._play_current()

    def queue_entry(self, text: str, effect: object) -> None:
        """Append an entry and play it when the animated sequence is ready."""
        self.add_entry(text, effect, play=True)

    def set_text(self, text: str) -> None:
        """Show text immediately without advancing the configured sequence."""
        self._playing = False
        self._stop_active_effect()
        if text:
            self.prepare_label(text)
        else:
            self.clear_text()

    def clear_text(self) -> None:
        """Hide the currently displayed text without deleting the layer."""
        self._playing = False
        self._stop_active_effect()
        self.clear_effect_widgets()
        if self.label is not None:
            self.label.clear()
            self.label.hide()
            self.label.setGraphicsEffect(None)

    def clear_entries(self) -> None:
        """Clear all entries from the sequence."""
        self.entries.clear()

    def remove_entry(self, index: int) -> None:
        """Remove an entry from the sequence."""
        del self.entries[index]

    def show(self) -> None:
        """Show and start the sequence once."""
        super().show()
        if not self._playing:
            self.start()

    def stop(self) -> None:
        """Stop the active text effect and hide the layer."""
        self._playing = False
        self._stop_active_effect()
        self.clear_effect_widgets()
        if self.label is not None:
            self.label.hide()
            self.label.setGraphicsEffect(None)
        super().hide()

    def resize(self, parent_width: int, parent_height: int) -> None:
        """Resize the text host to fill the splash."""
        if self.widget is not None:
            self.widget.resize(parent_width, parent_height)

    def start(self) -> None:
        """Start playing the configured text sequence."""
        if not self.entries:
            return
        self.current_index = 0
        self._completed_loops = 0
        self._playing = True
        self._play_current()

    def clear_effect_widgets(self) -> None:
        """Remove temporary effect widgets while keeping the primary label."""
        if self.widget is None:
            return
        for child in self.widget.findChildren(QWidget):
            if child is not self.label:
                child.deleteLater()

    def prepare_label(self, text: str) -> QLabel:
        """Configure and position the primary label for an effect."""
        if self.widget is None or self.label is None:
            msg = 'TextSequenceLayer must be attached before it can play text.'
            raise RuntimeError(msg)

        self.clear_effect_widgets()
        self.label.setGraphicsEffect(None)
        self.label.setText(text)
        if self.font is not None:
            self.label.setFont(self.font)
        self.label.setStyleSheet(self.text_style_sheet())
        self.label.adjustSize()
        self.position_widget(self.label)
        self.label.show()
        self.label.raise_()
        return self.label

    def create_text_label(
        self,
        parent: QWidget,
        text: str = '',
        *,
        include_background: bool = True,
    ) -> QLabel:
        """Create a label that paints this layer's text styling."""
        label = _LayerTextLabel(self, parent, include_background=include_background)
        make_transparent(label)
        label.setText(text)
        label.setStyleSheet(self.text_style_sheet(include_background=include_background))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if self.font is not None:
            label.setFont(self.font)
        return label

    def text_style_sheet(self, *, include_background: bool = True) -> str:
        """Return a stylesheet for text labels in this layer."""
        background = 'transparent'
        if include_background and self.background_color is not None:
            color = self.background_qcolor()
            if color is not None:
                red, green, blue, alpha = color.getRgb()
                background = f'rgba({red}, {green}, {blue}, {alpha})'
        return f'background-color: {background}; color: {self.color.name()};'

    def background_qcolor(self) -> QColor | None:
        """Return the configured background color with the opacity applied."""
        if self.background_color is None:
            return None
        color = QColor(self.background_color)
        color.setAlpha(round(color.alpha() * self.background_opacity))
        return color

    def shadow_qcolor(self) -> QColor | None:
        """Return the configured shadow color with the opacity applied."""
        if self.shadow_color is None:
            return None
        color = QColor(self.shadow_color)
        color.setAlpha(round(color.alpha() * self.shadow_opacity))
        return color

    def shadow_padding(self) -> tuple[int, int, int, int]:
        """Return left, top, right, and bottom padding needed for the shadow."""
        if self.shadow_color is None:
            return (0, 0, 0, 0)
        return (
            max(0, -self.shadow_x_offset),
            max(0, -self.shadow_y_offset),
            max(0, self.shadow_x_offset),
            max(0, self.shadow_y_offset),
        )

    def create_text_background(self, parent: QWidget, width: int, height: int) -> QWidget | None:
        """Create an optional background widget for multi-widget text effects."""
        if self.background_color is None:
            return None
        background = QWidget(parent)
        background.resize(width, height)
        background.setStyleSheet(self.text_style_sheet())
        return background

    def position_widget(self, widget: QWidget) -> None:
        """Position a text widget according to the layer settings."""
        if self.widget is None:
            return

        parent_width = self.widget.width()
        parent_height = self.widget.height()
        if self.x is None:
            x = (parent_width - widget.width()) // 2
        else:
            x = self.x

        if self.y is None:
            if self.position == 'bottom':
                y = parent_height - widget.height() - 64
            else:
                y = (parent_height - widget.height()) // 2
        else:
            y = self.y

        x += self.x_offset
        y += self.y_offset
        widget.move(x, y)

    def _play_current(self) -> None:
        if not self._playing or not self.entries:
            return
        if self.current_index >= len(self.entries):
            self._completed_loops += 1
            if self.loops is None or self._completed_loops < self.loops:
                self.current_index = 0
            else:
                self._playing = False
                return

        text, effect = self.entries[self.current_index]
        play = getattr(effect, 'play', None)
        if play is None:
            msg = f'Text effect must provide play(layer, text, finished_callback): {effect!r}'
            raise TypeError(msg)
        self._active_effect = effect
        play(self, text, self._entry_finished)

    def _entry_finished(self) -> None:
        if not self._playing:
            return
        self.current_index += 1
        self._play_current()

    def _stop_active_effect(self) -> None:
        if self._active_effect is None:
            return
        stop = getattr(self._active_effect, 'stop', None)
        if stop is not None:
            stop()
        self._active_effect = None


class _LayerTextLabel(QLabel):
    """QLabel that paints layer-managed backgrounds and text shadows."""

    def __init__(
        self,
        layer: TextSequenceLayer,
        parent: QWidget,
        *,
        include_background: bool,
    ) -> None:
        super().__init__(parent)
        self.layer = layer
        self.include_background = include_background

    def sizeHint(self) -> QSize:  # noqa: N802
        """Include shadow overflow in the label's adjusted size."""
        size = super().sizeHint()
        left, top, right, bottom = self.layer.shadow_padding()
        return QSize(size.width() + left + right, size.height() + top + bottom)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        """Include shadow overflow in the minimum label size."""
        size = super().minimumSizeHint()
        left, top, right, bottom = self.layer.shadow_padding()
        return QSize(size.width() + left + right, size.height() + top + bottom)

    def text_rect(self) -> QRect:
        """Return the text drawing rect inside any shadow padding."""
        left, top, right, bottom = self.layer.shadow_padding()
        return self.rect().adjusted(left, top, -right, -bottom)

    def paintEvent(self, event) -> None:  # noqa: N802
        """Paint the optional backing, shadow, and foreground text."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(self.font())

        if self.include_background:
            background = self.layer.background_qcolor()
            if background is not None:
                painter.fillRect(self.rect(), background)

        rect = self.text_rect()
        shadow = self.layer.shadow_qcolor()
        if shadow is not None:
            painter.setPen(shadow)
            painter.drawText(
                rect.translated(self.layer.shadow_x_offset, self.layer.shadow_y_offset),
                self.alignment(),
                self.text(),
            )

        painter.setPen(self.layer.color)
        painter.drawText(rect, self.alignment(), self.text())
        painter.end()
