"""Queue arbitrary animated text while startup work runs in the background."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from time import sleep


ROOT = Path(__file__).resolve().parents[1]
# Allow direct `python examples/dynamic_status.py` from a source checkout.
sys.path.insert(0, str(ROOT / 'src'))

from inspyre_splash import Splash, auto_splash
from inspyre_splash.layers import TextSequenceLayer


def add_text_stream(splash: Splash) -> TextSequenceLayer:
    """Add the animated text stream that startup work will append to."""
    return splash.add_text_sequence(
        position='bottom',
        y_offset=-92,
        font_size=28,
        color='#ffffff',
        background_color='#111827',
        background_opacity=0.72,
        shadow_color='#000000',
        shadow_opacity=0.72,
    )


def startup_work(
    splash: Splash,
    text_stream: TextSequenceLayer,
    cancel_event: threading.Event,
) -> str:
    """Pretend to load an app while appending animated text from a worker."""
    splash.add_text(
        'Peek-a-boo',
        position='center',
        font_size=48,
        color='#7dd3fc',
        background_color='#111827',
        background_opacity=0.58,
    )

    steps = [
        ('Reading configuration...', 'Configuration ready', {'type': 'typewriter', 'speed_ms': 28, 'hold_ms': 420}),
        (
            'Scanning network profiles...',
            'Profiles found',
            {'type': 'fly_in', 'direction': 'bottom', 'hold_ms': 420},
        ),
        ('Preparing tray application...', 'Tray ready', {'type': 'wipe_in', 'hold_ms': 420}),
    ]

    for status, complete_text, effect in steps:
        if cancel_event.is_set():
            splash.queue_text('Cancelled', layer=text_stream, effect='fade_in')
            return 'cancelled'

        splash.queue_text(
            status,
            layer=text_stream,
            effect=effect,
        )
        sleep(0.8)
        splash.queue_text(
            complete_text,
            layer=text_stream,
            effect={'type': 'fade_in', 'duration_ms': 260, 'hold_ms': 420},
        )

    splash.queue_text(
        'Startup complete',
        layer=text_stream,
        effect={'type': 'explode_in', 'hold_ms': 900},
    )
    sleep(1.6)
    return 'loaded'


def main() -> int:
    """Run a splash while startup work queues animated text updates."""
    splash = auto_splash(name='intro') or Splash(width=700, height=700)
    text_stream = add_text_stream(splash)
    splash.run_until(startup_work, splash, text_stream, cancel_kwarg='cancel_event')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
