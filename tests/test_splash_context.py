"""Context-manager behavior for Splash."""

from __future__ import annotations

import os
import sys
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

try:
    import PySide6  # noqa: F401
except ModuleNotFoundError:
    raise unittest.SkipTest('PySide6 is not installed.')

from inspyre_splash import Splash, SplashExit
from inspyre_splash.layers import TextSequenceLayer


class ImmediateEffect:
    """Test effect that displays text and immediately completes."""

    def play(self, layer: TextSequenceLayer, text: str, finished_callback) -> None:
        layer.prepare_label(text)
        finished_callback()


def process_until(splash: Splash, predicate: Callable[[], bool], timeout: float = 1.0) -> bool:
    """Pump Qt events until predicate returns true or timeout expires."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        splash.app.processEvents()
        if predicate():
            return True
        time.sleep(0.001)
    splash.app.processEvents()
    return predicate()


class SplashContextManagerTests(unittest.TestCase):
    def test_leave_exits_context_without_leaking_splash_exit(self) -> None:
        with Splash(width=32, height=32) as splash:
            splash.leave()

        self.assertFalse(splash.widget.isVisible())

    def test_splash_exit_subclasses_are_intentional_exits(self) -> None:
        class CustomSplashExit(SplashExit):
            pass

        with Splash(width=32, height=32) as splash:
            raise CustomSplashExit

        self.assertFalse(splash.widget.isVisible())

    def test_run_until_rejects_non_callable_work_before_starting_qt(self) -> None:
        with Splash(width=32, height=32) as splash:
            with self.assertRaisesRegex(TypeError, 'expected a callable'):
                splash.run_until(None)  # type: ignore[arg-type]

    def test_run_until_runs_work_on_worker_thread(self) -> None:
        def work() -> bool:
            return threading.current_thread() is not threading.main_thread()

        with Splash(width=32, height=32) as splash:
            self.assertTrue(splash.run_until(work, show=False))

    def test_start_until_returns_handle_for_cooperative_cancellation(self) -> None:
        started = threading.Event()

        def work(cancel_event: threading.Event) -> str:
            started.set()
            while not cancel_event.is_set():
                time.sleep(0.001)
            return 'cancelled'

        with Splash(width=32, height=32) as splash:
            task = splash.start_until(work, show=False, cancel_kwarg='cancel_event')
            self.assertTrue(started.wait(1.0))
            self.assertFalse(task.done())

            task.cancel(close=False)

            self.assertEqual(task.result(1.0), 'cancelled')
            self.assertTrue(task.cancelled())

    def test_start_until_uses_positional_cancel_event_for_task_cancellation(self) -> None:
        started = threading.Event()
        cancel_event = threading.Event()

        def work(temporal_pad: int, event: threading.Event) -> str:
            started.set()
            for _ in range(temporal_pad):
                if event.is_set():
                    return 'cancelled'
                time.sleep(0.001)
            return 'loaded'

        with Splash(width=32, height=32) as splash:
            task = splash.start_until(work, 1000, cancel_event, show=False)
            self.assertIs(task.cancel_event, cancel_event)
            self.assertTrue(started.wait(1.0))

            task.cancel(close=False)

            self.assertEqual(task.result(1.0), 'cancelled')
            self.assertTrue(cancel_event.is_set())

    def test_run_after_start_until_raises_instead_of_blocking_prompt(self) -> None:
        started = threading.Event()

        def work(cancel_event: threading.Event) -> str:
            started.set()
            while not cancel_event.is_set():
                time.sleep(0.001)
            return 'cancelled'

        with Splash(width=32, height=32) as splash:
            task = splash.start_until(work, show=False, cancel_kwarg='cancel_event')
            self.assertTrue(started.wait(1.0))

            with self.assertRaisesRegex(RuntimeError, 'Do not call splash.run'):
                splash.run()

            task.cancel(close=False)
            self.assertEqual(task.result(1.0), 'cancelled')

    def test_invoke_schedules_worker_callback_on_main_thread(self) -> None:
        called_on_main_thread: list[bool] = []
        callback_ran = threading.Event()

        with Splash(width=32, height=32) as splash:
            def callback() -> None:
                called_on_main_thread.append(threading.current_thread() is threading.main_thread())
                callback_ran.set()

            thread = threading.Thread(target=splash.invoke, args=(callback,))
            thread.start()
            thread.join()

            self.assertTrue(process_until(splash, callback_ran.is_set))

        self.assertEqual(called_on_main_thread, [True])

    def test_set_status_from_worker_updates_managed_text_layer(self) -> None:
        with Splash(width=64, height=64) as splash:
            thread = threading.Thread(
                target=splash.set_status,
                args=('Reading config...',),
                kwargs={'font_size': 12},
            )
            thread.start()
            thread.join()

            def status_updated() -> bool:
                layer = splash._status_layer
                return layer is not None and layer.label is not None and layer.label.text() == 'Reading config...'

            self.assertTrue(process_until(splash, status_updated))

    def test_add_text_without_effect_is_immediate_and_persistent(self) -> None:
        with Splash(width=64, height=64) as splash:
            layer = splash.add_text('Waiting for config', font_size=12)

            self.assertIs(layer, splash.layers[-1])
            self.assertIsNotNone(layer.label)
            self.assertEqual(layer.label.text(), 'Waiting for config')
            self.assertFalse(layer.label.isHidden())

    def test_post_text_from_worker_adds_one_off_text_layer(self) -> None:
        with Splash(width=64, height=64) as splash:
            initial_layer_count = len(splash.layers)
            thread = threading.Thread(
                target=splash.post_text,
                args=('Loaded config',),
                kwargs={
                    'font_size': 12,
                    'x': 4,
                    'y': 5,
                },
            )
            thread.start()
            thread.join()

            self.assertTrue(
                process_until(splash, lambda: len(splash.layers) == initial_layer_count + 1)
            )
            layer = splash.layers[-1]
            self.assertEqual(getattr(layer, 'label').text(), 'Loaded config')

    def test_add_text_from_worker_adds_one_off_text_layer(self) -> None:
        with Splash(width=64, height=64) as splash:
            initial_layer_count = len(splash.layers)
            worker_return: list[object] = []

            def add_text_from_worker() -> None:
                worker_return.append(
                    splash.add_text(
                        'Peek-a-boo',
                        font_size=12,
                        position='center',
                        color='#ff00aa',
                    )
                )

            thread = threading.Thread(target=add_text_from_worker)
            thread.start()
            thread.join()

            self.assertEqual(worker_return, [None])
            self.assertTrue(
                process_until(splash, lambda: len(splash.layers) == initial_layer_count + 1)
            )
            layer = splash.layers[-1]
            self.assertEqual(getattr(layer, 'label').text(), 'Peek-a-boo')

    def test_queue_text_from_worker_reuses_existing_animated_text_layer(self) -> None:
        with Splash(width=64, height=64) as splash:
            text_layer = splash.add_layer(TextSequenceLayer(entries=[], font_size=12))
            initial_layer_count = len(splash.layers)
            thread = threading.Thread(
                target=splash.queue_text,
                args=('Queued status update',),
                kwargs={'effect': ImmediateEffect()},
            )
            thread.start()
            thread.join()

            def text_was_queued() -> bool:
                return (
                    isinstance(text_layer, TextSequenceLayer)
                    and text_layer.label is not None
                    and text_layer.label.text() == 'Queued status update'
                )

            self.assertTrue(process_until(splash, text_was_queued))
            self.assertEqual(len(splash.layers), initial_layer_count)

    def test_add_text_sequence_creates_queueable_animated_text_layer(self) -> None:
        with Splash(width=64, height=64) as splash:
            text_layer = splash.add_text_sequence(font_size=12)
            splash.queue_text('Queued animation', layer=text_layer, effect=ImmediateEffect())

            self.assertIs(text_layer, splash.layers[-1])
            self.assertIsNotNone(text_layer.label)
            self.assertEqual(text_layer.label.text(), 'Queued animation')

    def test_splash_cannot_be_created_from_worker_thread(self) -> None:
        error: dict[str, BaseException] = {}

        def create_splash() -> None:
            try:
                Splash(width=32, height=32)
            except BaseException as exc:
                error['value'] = exc

        thread = threading.Thread(target=create_splash)
        thread.start()
        thread.join()

        self.assertIsInstance(error.get('value'), RuntimeError)
        self.assertIn('main thread', str(error['value']))

    def test_start_until_cannot_be_started_from_worker_thread(self) -> None:
        error: dict[str, BaseException] = {}

        with Splash(width=32, height=32) as splash:
            def start_until() -> None:
                try:
                    splash.start_until(lambda: None, show=False)
                except BaseException as exc:
                    error['value'] = exc

            thread = threading.Thread(target=start_until)
            thread.start()
            thread.join()

        self.assertIsInstance(error.get('value'), RuntimeError)
        self.assertIn('main thread', str(error['value']))


if __name__ == '__main__':
    unittest.main()
