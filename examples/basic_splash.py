"""Basic animated splash example.

Place an animated WebP, GIF, or APNG at assets/transparent_splash.webp before
running this script.
"""

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# Allow direct `python examples/basic_splash.py` from a source checkout.
sys.path.insert(0, str(ROOT / 'src'))

from inspyre_splash import Splash
from inspyre_splash.layers import AnimatedImageLayer


def main() -> int:
    """Run a splash with one animated image layer for five seconds."""
    splash = Splash(width=700, height=700, transparent=True, stay_on_top=True)
    splash.add_layer(
        AnimatedImageLayer(
            Path('assets/transparent_splash.webp'),
            loops=None,
            scale=1.0,
            position='center',
        )
    )
    splash.close_after_ms(5000)
    splash.show()
    return splash.run()


if __name__ == '__main__':
    raise SystemExit(main())
