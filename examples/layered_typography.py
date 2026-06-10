"""Layered splash example with static art, animation, and typography.

Place these assets before running:
- assets/transparent_45deg_glow_ellipse.png
- assets/transparent_splash.webp
"""

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# Allow direct `python examples/layered_typography.py` from a source checkout.
sys.path.insert(0, str(ROOT / 'src'))

from inspyre_splash import Splash
from inspyre_splash.effects import ExplodeIn, FlyIn, Typewriter, WipeIn
from inspyre_splash.layers import AnimatedImageLayer, ImageLayer, TextSequenceLayer


def main() -> int:
    """Run the layered typography splash example."""
    splash = Splash(width=700, height=700, transparent=True, stay_on_top=True)

    splash.add_layer(
        ImageLayer(
            Path('assets/transparent_45deg_glow_ellipse.png'),
            scale=1.15,
            position='center',
        )
    )
    splash.add_layer(
        AnimatedImageLayer(
            Path('assets/transparent_splash.webp'),
            loops=None,
            scale=1.0,
            position='center',
        )
    )
    splash.add_layer(
        TextSequenceLayer(
            entries=[
                ('TAYLOR SUITE', WipeIn()),
                ('Loading modules...', FlyIn(direction='bottom')),
                ('Almost there...', Typewriter(speed_ms=42)),
                ('READY', ExplodeIn()),
            ],
            font_family='Segoe UI',
            font_size=34,
            color='#ffffff',
            x=70,
            y=565,
            background_color='#111827',
            background_opacity=0.62,
            shadow_color='#000000',
            shadow_opacity=0.7,
            shadow_x_offset=3,
            shadow_y_offset=3,
            loops=None,
        )
    )

    splash.show()
    return splash.run()


if __name__ == '__main__':
    raise SystemExit(main())
