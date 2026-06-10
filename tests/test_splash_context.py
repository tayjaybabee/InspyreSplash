"""Context-manager behavior for Splash."""

from __future__ import annotations

import os
import sys
import threading
import time
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from inspyre_splash import Splash, SplashExit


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
