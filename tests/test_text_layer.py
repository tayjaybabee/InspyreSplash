"""Text layer positioning and background behavior."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from inspyre_splash import Splash
from inspyre_splash.layers import TextSequenceLayer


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


if __name__ == '__main__':
    unittest.main()
