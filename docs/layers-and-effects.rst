Layers and Effects
==================

InspyreSplash composes a splash window from ordered layers. The public layer
classes live in :mod:`inspyre_splash.layers`, and text effects live in
:mod:`inspyre_splash.effects`.

Layer Order
-----------

Layers render in the order they are added. Add background art first, animation
second, and text last when the text should sit above the images.

.. code-block:: python

   splash.add_layer(ImageLayer(Path('assets/background.png')))
   splash.add_layer(AnimatedImageLayer(Path('assets/spinner.webp')))
   splash.add_layer(text_layer)

Static Images
-------------

:class:`inspyre_splash.layers.ImageLayer` loads a single image into a
``QPixmap`` and positions it inside the splash.

.. code-block:: python

   ImageLayer(
       Path('assets/logo.png'),
       scale=1.0,
       position='center',
       x_offset=0,
       y_offset=0,
       fit_to_parent=True,
   )

Image layers fit inside the splash bounds by default so oversized art is not
unexpectedly clipped. Pass ``fit_to_parent=False`` when native pixel sizing and
intentional overflow are desired.

Animated Images
---------------

:class:`inspyre_splash.layers.AnimatedImageLayer` decodes animated WebP, GIF,
and APNG files through Pillow's ``ImageSequence`` support.

.. code-block:: python

   AnimatedImageLayer(
       Path('assets/transparent_splash.webp'),
       loops=None,
       scale=1.0,
       position='center',
   )

Per-frame durations are used when Pillow exposes them. Set ``loops=None`` for
forever or pass a positive integer for a finite number of loops.

Text Sequences
--------------

:class:`inspyre_splash.layers.TextSequenceLayer` plays entries in order. Each
entry is a ``(text, effect)`` tuple, and each effect must provide
``play(layer, text, finished_callback)``.

.. code-block:: python

   from inspyre_splash.effects import ExplodeIn, FlyIn, Typewriter, WipeIn
   from inspyre_splash.layers import TextSequenceLayer

   text_layer = TextSequenceLayer(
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

Positioning
-----------

Text sequence layers use ``position='center'`` by default. Use
``position='bottom'`` for bottom placement, or pass ``x`` and ``y`` to place the
text at an exact top-left pixel inside the splash window.

Image layers support ``position='center'``, ``'top-left'``, ``'top-right'``,
``'bottom-left'``, and ``'bottom-right'`` with optional ``x_offset`` and
``y_offset``.

Typography Styling
------------------

Use ``background_color`` and ``background_opacity`` to paint a backing behind
text. Use ``shadow_color``, ``shadow_opacity``, ``shadow_x_offset``, and
``shadow_y_offset`` for drop shadows.

Use ``custom_font_path`` to load a TTF or OTF file through Qt before building
the layer's ``QFont``.

Built-in Effects
----------------

- :class:`inspyre_splash.effects.FadeIn` fades text in and holds it.
- :class:`inspyre_splash.effects.FlyIn` moves text in from the left, right, top, or bottom.
- :class:`inspyre_splash.effects.Typewriter` reveals text one character at a time.
- :class:`inspyre_splash.effects.WipeIn` paints a left-to-right clipped reveal.
- :class:`inspyre_splash.effects.ExplodeIn` moves individual characters from scattered points into place.

Interrupting Layers
-------------------

All layers inherit :class:`inspyre_splash.layers.Layer`. Call
``layer.interrupt()`` to stop a layer uniformly. Animated layers stop their
timers, text layers stop the active effect, and static layers hide themselves.
