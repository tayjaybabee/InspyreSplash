"""Text layer positioning and background behavior."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

try:
    import PySide6  # noqa: F401
except ModuleNotFoundError:
    raise unittest.SkipTest('PySide6 is not installed.')

from inspyre_splash import Splash
from inspyre_splash.layers import TextSequenceLayer


class HoldEffect:
    """Test effect that waits until the test explicitly finishes it."""

    def __init__(self) -> None:
        self.finished_callback = None

    def play(self, layer: TextSequenceLayer, text: str, finished_callback) -> None:
        layer.prepare_label(text)
        self.finished_callback = finished_callback

    def finish(self) -> None:
        if self.finished_callback is not None:
            self.finished_callback()


class ImmediateEffect:
    """Test effect that displays text and immediately completes."""

    def play(self, layer: TextSequenceLayer, text: str, finished_callback) -> None:
        layer.prepare_label(text)
        finished_callback()


class TextSequenceLayerTests(unittest.TestCase):
    def test_absolute_coordinates_position_text_inside_splash(self) -> None:
        with Splash(width=320, height=240) as splash:
            layer = TextSequenceLayer(entries=[], x=17, y=23)
            layer.attach(splash.widget)
            layer.resize(splash.widget.width(), splash.widget.height())

            label = layer.prepare_label('Placed text')

        self.assertEqual(label.x(), 17)
        self.assertEqual(label.y(), 23)

    def test_text_background_uses_configured_opacity(self) -> None:
        with Splash(width=320, height=240) as splash:
            layer = TextSequenceLayer(
                entries=[],
                background_color='#336699',
                background_opacity=0.25,
            )
            layer.attach(splash.widget)
            layer.resize(splash.widget.width(), splash.widget.height())

            label = layer.prepare_label('Readable text')

        self.assertIn('background-color: rgba(51, 102, 153, 64);', label.styleSheet())

    def test_background_opacity_must_be_between_zero_and_one(self) -> None:
        with self.assertRaisesRegex(ValueError, 'background_opacity'):
            TextSequenceLayer(entries=[], background_color='#000000', background_opacity=1.5)

    def test_background_color_must_be_valid(self) -> None:
        with self.assertRaisesRegex(ValueError, 'Invalid background_color'):
            TextSequenceLayer(entries=[], background_color='not-a-color')

    def test_text_shadow_uses_configured_color_opacity_and_offsets(self) -> None:
        layer = TextSequenceLayer(
            entries=[],
            shadow_color='#000000',
            shadow_opacity=0.5,
            shadow_x_offset=4,
            shadow_y_offset=-6,
        )

        self.assertEqual(layer.shadow_qcolor().getRgb(), (0, 0, 0, 128))
        self.assertEqual(layer.shadow_padding(), (0, 6, 4, 0))

    def test_shadow_opacity_must_be_between_zero_and_one(self) -> None:
        with self.assertRaisesRegex(ValueError, 'shadow_opacity'):
            TextSequenceLayer(entries=[], shadow_color='#000000', shadow_opacity=-0.1)

    def test_shadow_color_must_be_valid(self) -> None:
        with self.assertRaisesRegex(ValueError, 'Invalid shadow_color'):
            TextSequenceLayer(entries=[], shadow_color='not-a-color')

    def test_queue_entry_starts_new_text_when_sequence_is_idle(self) -> None:
        with Splash(width=320, height=240) as splash:
            layer = TextSequenceLayer(entries=[('Original', ImmediateEffect())])
            layer.attach(splash.widget)
            layer.resize(splash.widget.width(), splash.widget.height())

            layer.queue_entry('Queued later', ImmediateEffect())

        self.assertIsNotNone(layer.label)
        self.assertEqual(layer.label.text(), 'Queued later')

    def test_queue_entry_added_while_playing_runs_after_current_effect(self) -> None:
        first_effect = HoldEffect()
        second_effect = HoldEffect()

        with Splash(width=320, height=240) as splash:
            layer = TextSequenceLayer(entries=[('First', first_effect)])
            layer.attach(splash.widget)
            layer.resize(splash.widget.width(), splash.widget.height())
            layer.start()

            layer.queue_entry('Second', second_effect)
            self.assertIsNotNone(layer.label)
            self.assertEqual(layer.label.text(), 'First')

            first_effect.finish()

        self.assertIsNotNone(layer.label)
        self.assertEqual(layer.label.text(), 'Second')


if __name__ == '__main__':
    unittest.main()
