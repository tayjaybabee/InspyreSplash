"""Prompt-friendly animated text queue updates with ``start_until()``."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from time import sleep


ROOT = Path(__file__).resolve().parents[1]
# Allow direct `python examples/interactive_dynamic_status.py` from a source checkout.
sys.path.insert(0, str(ROOT / 'src'))

from inspyre_splash import Splash, auto_splash
from inspyre_splash.layers import TextSequenceLayer


def add_text_stream(splash: Splash) -> TextSequenceLayer:
    """Add the animated text stream that the worker can append to."""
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
    """Append animated text messages without touching Qt widgets directly."""
    splash.add_text(
        'Peek-a-boo',
        position='center',
        font_size=48,
        color='#7dd3fc',
        background_color='#111827',
        background_opacity=0.58,
    )

    splash.queue_text(
        'Opening database...',
        layer=text_stream,
        effect={'type': 'typewriter', 'speed_ms': 24, 'hold_ms': 420},
    )
    sleep(0.7)
    if cancel_event.is_set():
        splash.queue_text('Cancelled', layer=text_stream)
        return 'cancelled'
    splash.queue_text(
        'Database online',
        layer=text_stream,
        effect={'type': 'fly_in', 'direction': 'bottom', 'hold_ms': 420},
    )

    splash.queue_text(
        'Loading plugins...',
        layer=text_stream,
        effect={'type': 'wipe_in', 'hold_ms': 420},
    )
    sleep(0.7)
    if cancel_event.is_set():
        splash.queue_text('Cancelled', layer=text_stream)
        return 'cancelled'
    splash.queue_text('Plugins loaded', layer=text_stream)

    splash.queue_text(
        'Building main window...',
        layer=text_stream,
        effect={'type': 'typewriter', 'speed_ms': 24, 'hold_ms': 420},
    )
    sleep(0.7)
    splash.queue_text('Main window ready', layer=text_stream)
    splash.queue_text(
        'Startup complete',
        layer=text_stream,
        effect={'type': 'explode_in', 'hold_ms': 900},
    )
    sleep(1.6)
    return 'loaded'


def main() -> int:
    """Start background work and keep pumping Qt events until it completes."""
    splash = auto_splash(name='intro') or Splash(width=700, height=700)
    text_stream = add_text_stream(splash)
    task = splash.start_until(startup_work, splash, text_stream, cancel_kwarg='cancel_event')
    task.wait()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
