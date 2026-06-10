"""Static and animated image layers."""

from pathlib import Path

from PIL import Image, ImageSequence
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from inspyre_splash.layers._utils import (
    Position,
    make_transparent,
    move_to_position,
    scaled_image_size,
)
from inspyre_splash.layers.base import Layer
from inspyre_splash.paths import require_file


class ImageLayer(Layer):
    """A static image layer backed by QPixmap."""

    def __init__(
        self,
        path: str | Path,
        *,
        scale: float = 1.0,
        position: Position = 'center',
        x_offset: int = 0,
        y_offset: int = 0,
        fit_to_parent: bool = True,
    ) -> None:
        super().__init__()
        self.path = require_file(path, 'image')
        self.scale = scale
        self.position = position
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.fit_to_parent = fit_to_parent
        self._source_pixmap: QPixmap | None = None

    def attach(self, parent: QWidget) -> None:
        """Create the image label and load the pixmap."""
        label = QLabel(parent)
        make_transparent(label)
        self.widget = label

        pixmap = QPixmap(str(self.path))
        if pixmap.isNull():
            msg = f'Could not load image: {self.path}'
            raise ValueError(msg)
        self._source_pixmap = pixmap

    def resize(self, parent_width: int, parent_height: int) -> None:
        """Scale and position the image label."""
        if not isinstance(self.widget, QLabel) or self._source_pixmap is None:
            return

        width, height = scaled_image_size(
            self._source_pixmap.width(),
            self._source_pixmap.height(),
            parent_width,
            parent_height,
            self.scale,
            self.fit_to_parent,
        )
        pixmap = self._source_pixmap.scaled(
            width,
            height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.widget.setPixmap(pixmap)
        self.widget.resize(pixmap.size())
        move_to_position(
            self.widget,
            parent_width,
            parent_height,
            self.position,
            self.x_offset,
            self.y_offset,
        )


class AnimatedImageLayer(Layer):
    """An animated image layer decoded with Pillow."""

    def __init__(
        self,
        path: str | Path,
        *,
        loops: int | None = None,
        scale: float = 1.0,
        position: Position = 'center',
        x_offset: int = 0,
        y_offset: int = 0,
        fit_to_parent: bool = True,
    ) -> None:
        super().__init__()
        self.path = require_file(path, 'animated image')
        if loops is not None and loops < 1:
            msg = 'loops must be None or a positive integer.'
            raise ValueError(msg)
        self.loops = loops
        self.scale = scale
        self.position = position
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.fit_to_parent = fit_to_parent

        self._frames: list[QPixmap] = []
        self._durations: list[int] = []
        self._timer: QTimer | None = None
        self._frame_index = 0
        self._completed_loops = 0
        self._parent_width = 1
        self._parent_height = 1

    def attach(self, parent: QWidget) -> None:
        """Create the image label and decode animation frames."""
        label = QLabel(parent)
        make_transparent(label)
        self.widget = label
        self._timer = QTimer(label)
        self._timer.timeout.connect(self._advance_frame)
        self._parent_width = parent.width()
        self._parent_height = parent.height()

        self._load_frames()
        self._show_frame(0)

    def resize(self, parent_width: int, parent_height: int) -> None:
        """Remember splash dimensions and reposition the current frame."""
        self._parent_width = parent_width
        self._parent_height = parent_height
        self._show_frame(self._frame_index)

    def hide(self) -> None:
        """Hide the animation and stop its timer."""
        self.stop()

    def show(self) -> None:
        """Show the animation and start playback."""
        super().show()
        self.start()

    def start(self) -> None:
        """Start or resume animated playback."""
        if self._timer is not None and len(self._frames) > 1 and not self._timer.isActive():
            self._timer.start(self._durations[self._frame_index])

    def stop(self) -> None:
        """Stop animated playback and hide the layer."""
        if self._timer is not None:
            self._timer.stop()
        super().hide()

    def _load_frames(self) -> None:
        with Image.open(self.path) as image:
            for frame in ImageSequence.Iterator(image):
                rgba = frame.convert('RGBA')
                duration = int(frame.info.get('duration', image.info.get('duration', 100)) or 100)
                self._frames.append(_pil_to_pixmap(rgba))
                self._durations.append(duration)

        if not self._frames:
            msg = f'No frames found in animated image: {self.path}'
            raise ValueError(msg)

    def _advance_frame(self) -> None:
        if not self._frames:
            return

        next_index = self._frame_index + 1
        if next_index >= len(self._frames):
            next_index = 0
            self._completed_loops += 1
            if self.loops is not None and self._completed_loops >= self.loops:
                if self._timer is not None:
                    self._timer.stop()
                return

        self._show_frame(next_index)
        if self._timer is not None:
            self._timer.start(self._durations[next_index])

    def _show_frame(self, index: int) -> None:
        if not isinstance(self.widget, QLabel) or not self._frames:
            return

        self._frame_index = index
        source = self._frames[index]
        width, height = scaled_image_size(
            source.width(),
            source.height(),
            self._parent_width,
            self._parent_height,
            self.scale,
            self.fit_to_parent,
        )
        pixmap = source.scaled(
            width,
            height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.widget.setPixmap(pixmap)
        self.widget.resize(pixmap.size())
        move_to_position(
            self.widget,
            self._parent_width,
            self._parent_height,
            self.position,
            self.x_offset,
            self.y_offset,
        )


def _pil_to_pixmap(image: Image.Image) -> QPixmap:
    data = image.tobytes('raw', 'RGBA')
    qimage = QImage(
        data,
        image.width,
        image.height,
        image.width * 4,
        QImage.Format.Format_RGBA8888,
    )
    return QPixmap.fromImage(qimage.copy())

