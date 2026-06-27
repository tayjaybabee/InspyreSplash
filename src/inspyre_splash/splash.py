"""Splash window orchestration."""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable
from types import TracebackType
from typing import Any
from typing import TYPE_CHECKING
from typing import Generic
from typing import Self
from typing import TypeVar

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget

if TYPE_CHECKING:
    from inspyre_splash.layers import Layer, TextSequenceLayer

T = TypeVar('T')
_EVENT_TYPE = type(threading.Event())
_TextEffect = object | str | dict[str, object] | None


_MAIN_THREAD_HELP = (
    'Qt requires splash widgets and QApplication.exec() to run on the main '
    'Python thread. Create and run Splash on the main thread. For a live REPL '
    'prompt, use splash.start_until(...), keep the returned handle, and cancel '
    'through that handle.'
)

_START_UNTIL_RUN_HELP = (
    'Splash.start_until() is the non-blocking API. Do not call splash.run() '
    'after it, because run() blocks the prompt. In IPython or ptipython, let '
    'the Qt input hook process events, or call task.process_events() manually.'
)

_DEFAULT_STATUS_TEXT_OPTIONS: dict[str, object] = {
    'font_size': 24,
    'color': '#ffffff',
    'position': 'bottom',
    'y_offset': -24,
    'background_color': '#111827',
    'background_opacity': 0.64,
    'shadow_color': '#000000',
    'shadow_opacity': 0.7,
}

_DEFAULT_ANIMATED_TEXT_OPTIONS: dict[str, object] = {
    'font_size': 28,
    'color': '#ffffff',
    'position': 'bottom',
    'y_offset': -72,
    'background_color': '#111827',
    'background_opacity': 0.64,
    'shadow_color': '#000000',
    'shadow_opacity': 0.7,
}

_DEFAULT_POST_TEXT_OPTIONS: dict[str, object] = {
    'font_size': 22,
    'color': '#ffffff',
    'position': 'bottom',
    'y_offset': -72,
    'background_color': '#111827',
    'background_opacity': 0.58,
    'shadow_color': '#000000',
    'shadow_opacity': 0.65,
}


class SplashExit(Exception):
    """Internal signal used to leave a Splash context intentionally."""


class _SplashSignalBridge(QObject):
    close_requested = Signal()
    exit_requested = Signal(int)
    callback_requested = Signal(object)


class SplashTask(Generic[T]):
    """Handle returned by non-blocking splash startup work."""

    def __init__(
        self,
        *,
        splash: Splash,
        thread: threading.Thread,
        result: dict[str, T],
        error: dict[str, BaseException],
        done_event: threading.Event,
        cancel_event: threading.Event,
    ) -> None:
        self.splash = splash
        self.thread = thread
        self._result = result
        self._error = error
        self._done_event = done_event
        self.cancel_event = cancel_event

    def cancel(self, *, close: bool = True) -> None:
        """Request cooperative cancellation and optionally close the splash."""
        self.cancel_event.set()
        if close:
            self.splash._close_threadsafe()

    def stop(self, *, close: bool = True) -> None:
        """Alias for cancel, useful from interactive sessions."""
        self.cancel(close=close)

    def cancelled(self) -> bool:
        """Return whether cancellation was requested."""
        return self.cancel_event.is_set()

    def done(self) -> bool:
        """Return whether the worker callable has finished."""
        return self._done_event.is_set()

    def running(self) -> bool:
        """Return whether the worker thread is still active."""
        return self.thread.is_alive()

    def wait(self, timeout: float | None = None, *, process_events: bool = True) -> bool:
        """Wait for the worker to finish, optionally pumping Qt events."""
        if not process_events or threading.current_thread() is not threading.main_thread():
            return self._done_event.wait(timeout)

        deadline = None
        if timeout is not None:
            deadline = time.monotonic() + timeout

        while not self._done_event.is_set():
            self.splash.app.processEvents()
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._done_event.wait(min(0.01, remaining))
            else:
                self._done_event.wait(0.01)

        self.splash.app.processEvents()
        return True

    def process_events(self) -> None:
        """Process pending Qt events once from the main thread."""
        _require_main_thread('SplashTask.process_events() must be called on the main thread.')
        self.splash.app.processEvents()

    def result(self, timeout: float | None = None) -> T:
        """Return the worker result, raising its exception if it failed."""
        if not self.wait(timeout):
            msg = 'SplashTask result was not ready before the timeout.'
            raise TimeoutError(msg)
        if 'value' in self._error:
            raise self._error['value']
        return self._result.get('value')  # type: ignore[return-value]

    def exception(self, timeout: float | None = None) -> BaseException | None:
        """Return the worker exception, or None if it completed successfully."""
        if not self.wait(timeout):
            msg = 'SplashTask exception was not ready before the timeout.'
            raise TimeoutError(msg)
        return self._error.get('value')


class Splash:
    """Manage a transparent, frameless splash widget and its ordered layers."""

    def __init__(
        self,
        *,
        width: int = 700,
        height: int = 700,
        transparent: bool = True,
        stay_on_top: bool = True,
    ) -> None:
        _require_main_thread('Splash must be created on the main thread.')

        self.app = QApplication.instance()
        if self.app is None:
            self.app = QApplication(sys.argv)

        self.widget = QWidget()
        self.widget.setFixedSize(width, height)
        self.widget.setObjectName('InspyreSplash')

        flags = Qt.WindowType.FramelessWindowHint
        if stay_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.widget.setWindowFlags(flags)

        if transparent:
            self.widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
            self.widget.setStyleSheet('background: transparent;')

        self.layers: list[Layer] = []
        self._signals = _SplashSignalBridge(self.widget)
        self._signals.close_requested.connect(self.close)
        self._signals.exit_requested.connect(self.exit)
        self._signals.callback_requested.connect(_invoke_callback)
        self._run_until_threads: list[threading.Thread] = []
        self._nonblocking_until_threads: list[threading.Thread] = []
        self._status_layer: TextSequenceLayer | None = None
        self._animated_text_layer: TextSequenceLayer | None = None
        self._center_on_primary_screen()

    def __repr__(self) -> str:
        """Return a compact representation for interactive sessions."""
        width = self.widget.width()
        height = self.widget.height()
        layer_count = len(self.layers)
        return f'{type(self).__name__}(width={width}, height={height}, layers={layer_count})'

    def __enter__(self) -> Self:
        """Return the splash for use as a cleanup context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        """Stop layers and close the splash when leaving a context block."""
        self.close()
        return exc_type is not None and issubclass(exc_type, SplashExit)

    def add_layer(self, layer: Layer) -> Layer:
        """Attach a layer to the splash and keep it above earlier layers."""
        _require_main_thread('Splash.add_layer() must be called on the main thread.')
        self.layers.append(layer)
        layer.attach(self.widget)
        layer.resize(self.widget.width(), self.widget.height())
        layer.show()
        layer.raise_()
        return layer

    def invoke(self, callback: Callable[..., object], *args: object, **kwargs: object) -> None:
        """Run ``callback`` on the Qt thread, scheduling it when called from a worker.

        This is the low-level bridge for background work that needs to update
        splash UI safely. The callback is called immediately when already on the
        Qt thread; otherwise it is queued through Qt's signal system.
        """
        if not callable(callback):
            msg = 'Splash.invoke() expected a callable.'
            raise TypeError(msg)

        def run_callback() -> None:
            callback(*args, **kwargs)

        if self._on_qt_thread():
            run_callback()
        else:
            self._signals.callback_requested.emit(run_callback)

    def set_status(self, text: str, **layer_options: object) -> None:
        """Set a reusable status line from the Qt thread or a worker thread.

        The first call creates a managed text layer. Later calls update that
        same layer in place, which keeps startup workers from piling up status
        widgets while progress messages change.
        """
        if not self._on_qt_thread():
            self.invoke(self.set_status, text, **layer_options)
            return

        layer = self._ensure_status_layer(**layer_options)
        layer.set_text(text)

    def clear_status(self) -> None:
        """Hide the managed status line from the Qt thread or a worker thread."""
        if not self._on_qt_thread():
            self.invoke(self.clear_status)
            return

        if self._status_layer is not None:
            self._status_layer.clear_text()

    def queue_text(
        self,
        text: str,
        *,
        effect: _TextEffect = None,
        layer: TextSequenceLayer | None = None,
        **layer_options: object,
    ) -> None:
        """Append text to an animated text sequence from any thread.

        The text is added to ``layer`` when one is provided. Otherwise the
        splash reuses the first existing :class:`TextSequenceLayer`, including
        one loaded from ``splash.json``. If no text sequence exists yet, a
        managed sequence layer is created from ``layer_options``.
        """
        if not self._on_qt_thread():
            self.invoke(self.queue_text, text, effect=effect, layer=layer, **layer_options)
            return

        target = layer or self._ensure_animated_text_layer(**layer_options)
        target.queue_entry(text, _coerce_text_effect(effect))

    def add_text_sequence(self, **layer_options: object) -> TextSequenceLayer:
        """Add an empty animated text sequence layer and return it.

        Use this when startup work should append arbitrary animated messages to
        a dedicated text stream with :meth:`queue_text`.
        """
        _require_main_thread('Splash.add_text_sequence() must be called on the main thread.')

        from inspyre_splash.layers import TextSequenceLayer

        options = _text_layer_options(_DEFAULT_ANIMATED_TEXT_OPTIONS, layer_options)
        layer = TextSequenceLayer(entries=[], **options)
        self.add_layer(layer)
        self._animated_text_layer = layer
        return layer

    def add_text(
        self,
        text: str,
        *,
        effect: _TextEffect = None,
        **layer_options: object,
    ) -> TextSequenceLayer | None:
        """Add a one-off text layer.

        When ``effect`` is omitted, the text is displayed immediately and stays
        visible until the layer is interrupted or the splash closes. Pass an
        effect name, effect object, or effect definition dictionary to animate
        the text instead.

        The created layer is returned when called on the Qt thread. Calls from
        background worker functions are queued onto the Qt thread and return
        ``None`` because the layer is created asynchronously.
        """
        if not self._on_qt_thread():
            self.invoke(self.add_text, text, effect=effect, **layer_options)
            return None

        from inspyre_splash.layers import TextSequenceLayer

        options = _text_layer_options(_DEFAULT_POST_TEXT_OPTIONS, layer_options)
        if effect is None:
            layer = TextSequenceLayer(entries=[], **options)
            self.add_layer(layer)
            layer.set_text(text)
            return layer

        layer = TextSequenceLayer(entries=[(text, _coerce_text_effect(effect))], **options)
        return self.add_layer(layer)

    def post_text(
        self,
        text: str,
        *,
        effect: _TextEffect = None,
        **layer_options: object,
    ) -> None:
        """Queue a one-off text layer from the Qt thread or a worker thread."""
        self.invoke(self.add_text, text, effect=effect, **layer_options)

    def show(self) -> None:
        """Show the splash widget."""
        _require_main_thread('Splash.show() must be called on the main thread.')
        self._center_on_primary_screen()
        self.widget.show()

    def run(self) -> int:
        """Start the blocking Qt event loop."""
        _require_main_thread('Splash.run() must be called on the main thread.')
        self._nonblocking_until_threads = [
            thread for thread in self._nonblocking_until_threads if thread.is_alive()
        ]
        if self._nonblocking_until_threads:
            raise RuntimeError(_START_UNTIL_RUN_HELP)
        if QThread.currentThread().loopLevel() > 0:
            return 0
        return int(self.app.exec())

    def run_until(
        self,
        work: Callable[..., T],
        *args: object,
        show: bool = True,
        close_on_done: bool = True,
        return_code: int = 0,
        **kwargs: object,
    ) -> T:
        """Run work while the splash is active, then stop the splash."""
        _require_main_thread('Splash.run_until() must be called on the main thread.')
        if not callable(work):
            msg = (
                'run_until() expected a callable. Pass the function object first '
                'and its arguments separately, for example: '
                'splash.run_until(load_application, config).'
            )
            raise TypeError(msg)

        if QThread.currentThread().loopLevel() > 0:
            msg = 'run_until() cannot be called from inside an already-running Qt event loop.'
            raise RuntimeError(msg)

        task = self._start_until(
            work,
            *args,
            show=show,
            close_on_done=close_on_done,
            return_code=return_code,
            exit_event_loop_on_done=True,
            **kwargs,
        )
        self.run()
        return task.result()

    def start_until(
        self,
        work: Callable[..., T],
        *args: object,
        show: bool = True,
        close_on_done: bool = True,
        return_code: int = 0,
        cancel_kwarg: str | None = None,
        cancel_event: threading.Event | None = None,
        enable_ipython_gui: bool = True,
        **kwargs: object,
    ) -> SplashTask[T]:
        """Start work while the splash stays responsive, returning a handle."""
        _require_main_thread('Splash.start_until() must be called on the main thread.')
        if enable_ipython_gui:
            _enable_ipython_qt_inputhook()
        return self._start_until(
            work,
            *args,
            show=show,
            close_on_done=close_on_done,
            return_code=return_code,
            cancel_kwarg=cancel_kwarg,
            cancel_event=cancel_event,
            exit_event_loop_on_done=False,
            **kwargs,
        )

    def _start_until(
        self,
        work: Callable[..., T],
        *args: object,
        show: bool,
        close_on_done: bool,
        return_code: int,
        cancel_kwarg: str | None = None,
        cancel_event: threading.Event | None = None,
        exit_event_loop_on_done: bool = False,
        **kwargs: object,
    ) -> SplashTask[T]:
        """Shared implementation for blocking and non-blocking startup work."""
        _require_main_thread('Splash.start_until() must be called on the main thread.')
        if not callable(work):
            msg = (
                'start_until() expected a callable. Pass the function object first '
                'and its arguments separately, for example: '
                'splash.start_until(load_application, config).'
            )
            raise TypeError(msg)

        result: dict[str, T] = {}
        error: dict[str, BaseException] = {}
        done_event = threading.Event()
        task_cancel_event = cancel_event or _find_cancel_event(args, kwargs) or threading.Event()
        work_kwargs = dict(kwargs)
        if cancel_kwarg is not None:
            work_kwargs[cancel_kwarg] = task_cancel_event

        def worker() -> None:
            try:
                result['value'] = work(*args, **work_kwargs)
            except BaseException as exc:
                error['value'] = exc
            finally:
                done_event.set()
                self._signals.callback_requested.emit(finish_work)

        def finish_work() -> None:
            if thread in self._run_until_threads:
                self._run_until_threads.remove(thread)
            if thread in self._nonblocking_until_threads:
                self._nonblocking_until_threads.remove(thread)
            if close_on_done:
                if exit_event_loop_on_done:
                    self.exit(return_code)
                else:
                    self.close()
            elif exit_event_loop_on_done:
                self.app.exit(return_code)

        thread = threading.Thread(target=worker, name='InspyreSplashWorker', daemon=True)
        self._run_until_threads.append(thread)
        if not exit_event_loop_on_done:
            self._nonblocking_until_threads.append(thread)

        if show:
            self.show()

        thread.start()
        return SplashTask(
            splash=self,
            thread=thread,
            result=result,
            error=error,
            done_event=done_event,
            cancel_event=task_cancel_event,
        )

    def close_after_ms(self, ms: int) -> None:
        """Close the splash after the given number of milliseconds."""
        _require_main_thread('Splash.close_after_ms() must be called on the main thread.')
        QTimer.singleShot(ms, self.close)

    def exit_after_ms(self, ms: int, return_code: int = 0) -> None:
        """Close the splash and exit the Qt event loop after a delay."""
        _require_main_thread('Splash.exit_after_ms() must be called on the main thread.')
        QTimer.singleShot(ms, lambda: self.exit(return_code))

    def close(self) -> None:
        """Stop all layers and close the splash widget."""
        _require_main_thread('Splash.close() must be called on the main thread.')
        for layer in reversed(self.layers):
            layer.interrupt()
        self.widget.close()

    def exit(self, return_code: int = 0) -> None:
        """Close the splash and ask the Qt event loop to return."""
        _require_main_thread('Splash.exit() must be called on the main thread.')
        self.close()
        self.app.exit(return_code)

    def stop(self, return_code: int = 0) -> None:
        """Stop the splash and return from run(), from any thread."""
        if QThread.currentThread() == self.app.thread():
            self.exit(return_code)
        else:
            self._signals.exit_requested.emit(return_code)

    def leave(self, return_code: int = 0) -> None:
        """Close the splash, exit Qt, and leave the current context block."""
        _require_main_thread('Splash.leave() must be called on the main thread.')
        self.exit(return_code)
        raise SplashExit

    def finish(self, main_window: QWidget | None = None) -> None:
        """Close the splash and optionally show and activate a main window."""
        _require_main_thread('Splash.finish() must be called on the main thread.')
        self.close()
        if main_window is not None:
            main_window.show()
            main_window.raise_()
            main_window.activateWindow()

    def _close_threadsafe(self) -> None:
        if self._on_qt_thread():
            self.close()
        else:
            self._signals.close_requested.emit()

    def _ensure_status_layer(self, **layer_options: object) -> TextSequenceLayer:
        if self._status_layer is not None:
            return self._status_layer

        from inspyre_splash.layers import TextSequenceLayer

        options = _text_layer_options(_DEFAULT_STATUS_TEXT_OPTIONS, layer_options)
        layer = TextSequenceLayer(entries=[], **options)
        self.add_layer(layer)
        self._status_layer = layer
        return layer

    def _ensure_animated_text_layer(self, **layer_options: object) -> TextSequenceLayer:
        if self._animated_text_layer is not None:
            return self._animated_text_layer

        from inspyre_splash.layers import TextSequenceLayer

        for layer in reversed(self.layers):
            if isinstance(layer, TextSequenceLayer):
                self._animated_text_layer = layer
                return layer

        return self.add_text_sequence(**layer_options)

    def _on_qt_thread(self) -> bool:
        return QThread.currentThread() == self.app.thread()

    def _center_on_primary_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        x = geometry.x() + (geometry.width() - self.widget.width()) // 2
        y = geometry.y() + (geometry.height() - self.widget.height()) // 2
        self.widget.move(x, y)


def _invoke_callback(callback: Callable[[], None]) -> None:
    callback()


def _text_layer_options(
    defaults: dict[str, object],
    overrides: dict[str, object],
) -> dict[str, Any]:
    options = dict(defaults)
    options.update(overrides)
    options.pop('entries', None)
    return options


def _coerce_text_effect(effect: _TextEffect) -> object:
    if effect is None:
        from inspyre_splash.effects import FadeIn

        return FadeIn(duration_ms=220, hold_ms=0)

    if isinstance(effect, str):
        return _build_named_text_effect(effect)

    if isinstance(effect, dict):
        raw_effect_type = effect.get('type') or effect.get('name')
        kwargs = {key: value for key, value in effect.items() if key not in {'type', 'name'}}
        return _build_named_text_effect(raw_effect_type, **kwargs)

    if getattr(effect, 'play', None) is None:
        msg = f'Text effect must provide play(layer, text, finished_callback): {effect!r}'
        raise TypeError(msg)
    return effect


def _build_named_text_effect(raw_effect_type: object, **kwargs: object) -> object:
    if not isinstance(raw_effect_type, str):
        msg = f'Text effect requires a string type: {raw_effect_type!r}'
        raise ValueError(msg)

    normalized = raw_effect_type.strip().lower().replace('-', '_')
    aliases = {
        'explode': 'explode_in',
        'explode_in': 'explode_in',
        'fade': 'fade_in',
        'fade_in': 'fade_in',
        'fly': 'fly_in',
        'fly_in': 'fly_in',
        'type': 'typewriter',
        'typewriter': 'typewriter',
        'wipe': 'wipe_in',
        'wipe_in': 'wipe_in',
    }
    try:
        effect_type = aliases[normalized]
    except KeyError as exc:
        msg = f'Unsupported text effect type: {raw_effect_type!r}'
        raise ValueError(msg) from exc

    from inspyre_splash.effects import ExplodeIn, FadeIn, FlyIn, Typewriter, WipeIn

    effect_classes = {
        'explode_in': ExplodeIn,
        'fade_in': FadeIn,
        'fly_in': FlyIn,
        'typewriter': Typewriter,
        'wipe_in': WipeIn,
    }
    return effect_classes[effect_type](**kwargs)


def _find_cancel_event(args: tuple[object, ...], kwargs: dict[str, object]) -> threading.Event | None:
    """Return a user-supplied cancellation event from worker arguments."""
    for value in (*args, *kwargs.values()):
        if isinstance(value, _EVENT_TYPE):
            return value
    return None


def _enable_ipython_qt_inputhook() -> bool:
    """Enable IPython's Qt inputhook when running inside an IPython shell."""
    try:
        from IPython import get_ipython
    except ImportError:
        return False

    shell = get_ipython()
    if shell is None:
        return False

    enable_gui = getattr(shell, 'enable_gui', None)
    if enable_gui is None:
        return False

    try:
        enable_gui('qt')
    except Exception:
        return False
    return True


def _require_main_thread(prefix: str) -> None:
    """Raise a clear error before Qt emits thread-affinity warnings."""
    if threading.current_thread() is threading.main_thread():
        return
    raise RuntimeError(f'{prefix} {_MAIN_THREAD_HELP}')
