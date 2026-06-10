"""Built-in animated text effects."""

from __future__ import annotations

import random
from collections.abc import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPauseAnimation,
    QPoint,
    Property,
    QPropertyAnimation,
    QRect,
    QSequentialAnimationGroup,
    QTimer,
    Qt,
)
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QGraphicsOpacityEffect, QWidget

from inspyre_splash.layers import TextSequenceLayer


def _make_text_widget_transparent(widget: QWidget) -> None:
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)


class FadeIn:
    """Fade text in, hold briefly, then continue."""

    def __init__(self, duration_ms: int = 650, hold_ms: int = 650) -> None:
        self.duration_ms = duration_ms
        self.hold_ms = hold_ms
        self._animation: QSequentialAnimationGroup | None = None

    def play(
        self,
        layer: TextSequenceLayer,
        text: str,
        finished_callback: Callable[[], None],
    ) -> None:
        """Play the fade-in effect."""
        label = layer.prepare_label(text)
        opacity = QGraphicsOpacityEffect(label)
        opacity.setOpacity(0.0)
        label.setGraphicsEffect(opacity)

        fade = QPropertyAnimation(opacity, b'opacity')
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setDuration(self.duration_ms)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        group = QSequentialAnimationGroup(label)
        group.addAnimation(fade)
        group.addAnimation(QPauseAnimation(self.hold_ms))
        group.finished.connect(lambda: _finish_label(label, finished_callback))
        self._animation = group
        group.start()

    def stop(self) -> None:
        """Stop the active animation."""
        if self._animation is not None:
            self._animation.stop()
            self._animation = None


class FlyIn:
    """Move text in from a direction while fading it up."""

    def __init__(
        self,
        duration_ms: int = 700,
        hold_ms: int = 650,
        distance: int = 80,
        direction: str = 'left',
    ) -> None:
        self.duration_ms = duration_ms
        self.hold_ms = hold_ms
        self.distance = distance
        self.direction = direction
        self._animation: QSequentialAnimationGroup | None = None

    def play(
        self,
        layer: TextSequenceLayer,
        text: str,
        finished_callback: Callable[[], None],
    ) -> None:
        """Play the fly-in effect."""
        label = layer.prepare_label(text)
        end_pos = label.pos()
        start_pos = QPoint(end_pos)
        if self.direction == 'right':
            start_pos.setX(start_pos.x() + self.distance)
        elif self.direction == 'top':
            start_pos.setY(start_pos.y() - self.distance)
        elif self.direction == 'bottom':
            start_pos.setY(start_pos.y() + self.distance)
        else:
            start_pos.setX(start_pos.x() - self.distance)
        label.move(start_pos)

        opacity = QGraphicsOpacityEffect(label)
        opacity.setOpacity(0.0)
        label.setGraphicsEffect(opacity)

        move = QPropertyAnimation(label, b'pos')
        move.setStartValue(start_pos)
        move.setEndValue(end_pos)
        move.setDuration(self.duration_ms)
        move.setEasingCurve(QEasingCurve.Type.OutCubic)

        fade = QPropertyAnimation(opacity, b'opacity')
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setDuration(self.duration_ms)

        parallel = QParallelAnimationGroup()
        parallel.addAnimation(move)
        parallel.addAnimation(fade)

        group = QSequentialAnimationGroup(label)
        group.addAnimation(parallel)
        group.addAnimation(QPauseAnimation(self.hold_ms))
        group.finished.connect(lambda: _finish_label(label, finished_callback))
        self._animation = group
        group.start()

    def stop(self) -> None:
        """Stop the active animation."""
        if self._animation is not None:
            self._animation.stop()
            self._animation = None


class Typewriter:
    """Reveal text one character at a time."""

    def __init__(self, speed_ms: int = 45, hold_ms: int = 650) -> None:
        self.speed_ms = speed_ms
        self.hold_ms = hold_ms
        self._timer: QTimer | None = None
        self._hold_timer: QTimer | None = None

    def play(
        self,
        layer: TextSequenceLayer,
        text: str,
        finished_callback: Callable[[], None],
    ) -> None:
        """Play the typewriter effect."""
        label = layer.prepare_label('')
        label.setText('')
        label.adjustSize()
        layer.position_widget(label)

        index = 0
        timer = QTimer(label)

        def tick() -> None:
            nonlocal index
            index += 1
            label.setText(text[:index])
            label.adjustSize()
            layer.position_widget(label)
            if index >= len(text):
                timer.stop()
                hold_timer = QTimer(label)
                hold_timer.setSingleShot(True)
                hold_timer.timeout.connect(lambda: _finish_label(label, finished_callback))
                self._hold_timer = hold_timer
                hold_timer.start(self.hold_ms)

        timer.timeout.connect(tick)
        self._timer = timer
        timer.start(max(1, self.speed_ms))

    def stop(self) -> None:
        """Stop active typewriter timers."""
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self._hold_timer is not None:
            self._hold_timer.stop()
            self._hold_timer = None


class WipeIn:
    """Reveal text with a left-to-right clipped paint pass."""

    def __init__(self, duration_ms: int = 750, hold_ms: int = 650) -> None:
        self.duration_ms = duration_ms
        self.hold_ms = hold_ms
        self._animation: QSequentialAnimationGroup | None = None

    def play(
        self,
        layer: TextSequenceLayer,
        text: str,
        finished_callback: Callable[[], None],
    ) -> None:
        """Play the wipe-in effect."""
        if layer.widget is None:
            msg = 'TextSequenceLayer must be attached before WipeIn can play.'
            raise RuntimeError(msg)

        layer.clear_effect_widgets()
        if layer.label is not None:
            layer.label.hide()

        widget = _WipeTextWidget(text, layer)
        widget.setParent(layer.widget)
        widget.adjust_to_text()
        layer.position_widget(widget)
        widget.show()
        widget.raise_()

        wipe = QPropertyAnimation(widget, b'progress')
        wipe.setStartValue(0.0)
        wipe.setEndValue(1.0)
        wipe.setDuration(self.duration_ms)
        wipe.setEasingCurve(QEasingCurve.Type.OutCubic)

        group = QSequentialAnimationGroup(widget)
        group.addAnimation(wipe)
        group.addAnimation(QPauseAnimation(self.hold_ms))
        group.finished.connect(lambda: _finish_widget(widget, finished_callback))
        self._animation = group
        group.start()

    def stop(self) -> None:
        """Stop the active animation."""
        if self._animation is not None:
            self._animation.stop()
            self._animation = None


class ExplodeIn:
    """Animate individual characters from scattered points into the word."""

    def __init__(self, duration_ms: int = 850, hold_ms: int = 700, spread: int = 120) -> None:
        self.duration_ms = duration_ms
        self.hold_ms = hold_ms
        self.spread = spread
        self._animation: QSequentialAnimationGroup | None = None

    def play(
        self,
        layer: TextSequenceLayer,
        text: str,
        finished_callback: Callable[[], None],
    ) -> None:
        """Play the explode-in effect."""
        if layer.widget is None or layer.font is None:
            msg = 'TextSequenceLayer must be attached before ExplodeIn can play.'
            raise RuntimeError(msg)

        layer.clear_effect_widgets()
        if layer.label is not None:
            layer.label.hide()

        measure = QLabel(text, layer.widget)
        measure.setFont(layer.font)
        measure.adjustSize()
        layer.position_widget(measure)
        origin = measure.pos()
        measure.deleteLater()

        background = layer.create_text_background(layer.widget, measure.width(), measure.height())
        if background is not None:
            background.move(origin)
            background.show()
            background.raise_()

        left_pad, top_pad, _, _ = layer.shadow_padding()
        parallel = QParallelAnimationGroup()
        cursor_x = origin.x()
        for char in text:
            label = layer.create_text_label(layer.widget, char, include_background=False)
            label.adjustSize()
            end_pos = QPoint(cursor_x - left_pad, origin.y() - top_pad)
            start_pos = QPoint(
                end_pos.x() + random.randint(-self.spread, self.spread),
                end_pos.y() + random.randint(-self.spread, self.spread),
            )
            label.move(start_pos)
            label.show()
            label.raise_()

            opacity = QGraphicsOpacityEffect(label)
            opacity.setOpacity(0.0)
            label.setGraphicsEffect(opacity)

            move = QPropertyAnimation(label, b'pos')
            move.setStartValue(start_pos)
            move.setEndValue(end_pos)
            move.setDuration(self.duration_ms)
            move.setEasingCurve(QEasingCurve.Type.OutBack)

            fade = QPropertyAnimation(opacity, b'opacity')
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setDuration(self.duration_ms)

            parallel.addAnimation(move)
            parallel.addAnimation(fade)
            cursor_x += label.fontMetrics().horizontalAdvance(char)

        group = QSequentialAnimationGroup(layer.widget)
        group.addAnimation(parallel)
        group.addAnimation(QPauseAnimation(self.hold_ms))
        group.finished.connect(lambda: _finish_widget(layer.widget, finished_callback))
        self._animation = group
        group.start()

    def stop(self) -> None:
        """Stop the active animation."""
        if self._animation is not None:
            self._animation.stop()
            self._animation = None


class _WipeTextWidget(QWidget):
    def __init__(self, text: str, layer: TextSequenceLayer) -> None:
        super().__init__(layer.widget)
        self.text = text
        self.layer = layer
        self._progress = 0.0
        _make_text_widget_transparent(self)

    def get_progress(self) -> float:
        return self._progress

    def set_progress(self, value: float) -> None:
        self._progress = max(0.0, min(1.0, value))
        self.update()

    progress = Property(float, get_progress, set_progress)

    def adjust_to_text(self) -> None:
        if self.layer.font is not None:
            self.setFont(self.layer.font)
        metrics = self.fontMetrics()
        rect = metrics.boundingRect(self.text)
        left, top, right, bottom = self.layer.shadow_padding()
        self.resize(rect.width() + 8 + left + right, metrics.height() + 8 + top + bottom)

    def text_rect(self) -> QRect:
        left, top, right, bottom = self.layer.shadow_padding()
        return self.rect().adjusted(left, top, -right, -bottom)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(self.font())
        background = self.layer.background_qcolor()
        if background is not None:
            painter.fillRect(self.rect(), background)
        clip_width = int(self.width() * self._progress)
        painter.setClipRect(QRect(0, 0, clip_width, self.height()))

        text_rect = self.text_rect()
        shadow = self.layer.shadow_qcolor()
        if shadow is not None:
            painter.setPen(shadow)
            painter.drawText(
                text_rect.translated(self.layer.shadow_x_offset, self.layer.shadow_y_offset),
                Qt.AlignmentFlag.AlignCenter,
                self.text,
            )

        painter.setPen(self.layer.color)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self.text)
        painter.end()


def _finish_label(label: QLabel, finished_callback: Callable[[], None]) -> None:
    label.setGraphicsEffect(None)
    finished_callback()


def _finish_widget(widget: QWidget, finished_callback: Callable[[], None]) -> None:
    widget.setGraphicsEffect(None)
    finished_callback()
