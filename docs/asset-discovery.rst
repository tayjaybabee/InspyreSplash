Package Asset Discovery
=======================

Host applications can keep splash assets beside their own package and ask
InspyreSplash to discover them. Discovery is enabled by default for the asset
helper calls, and can be disabled with any of these controls:

- Pass ``enabled=False`` to ``auto_splash()`` or ``discover_splash_definitions()``.
- Call ``configure_auto_discovery(False)``.
- Set ``INSPYRE_SPLASH_AUTO_DISCOVERY=0``.

Search Locations
----------------

When a package is provided, or inferred from the caller, InspyreSplash searches
these locations in order:

1. The host package directory.
2. ``PlatformDirs(appname='<package-name>').user_data_path``.

If no caller package can be inferred, such as from IPython or from running a
package file directly as ``python src/your_app/splash.py``, discovery checks the
directly executed package file and then falls back to the current working
directory plus any import packages under ``./src``. This keeps smoke tests
ergonomic:

.. code-block:: python

   from inspyre_splash import auto_splash

   splash = auto_splash(name='intro')

Each search root supports these layouts:

.. code-block:: text

   your_app/
     splash.json
     splash/
       intro/
         splash.json
         transparent_splash.webp
         glow.png
       updater/
         splash.json
         updater.webp
     assets/
       splashes/
         release/
           inspyre-splash.json
           release.webp

Supported config filenames are ``inspyre-splash.json``,
``inspyre_splash.json``, and ``splash.json``.

Basic Usage
-----------

Inside the host package, ``auto_splash()`` can infer the top-level caller
package:

.. code-block:: python

   from inspyre_splash import auto_splash


   def launch():
       splash = auto_splash(name='intro')
       if splash is None:
           return load_application()

       main_window = splash.run_until(load_application)
       splash.finish(main_window)
       splash.run()

For tests, scripts, or command-line entry points, pass the package explicitly:

.. code-block:: python

   from inspyre_splash import auto_splash

   splash = auto_splash('your_app', name='intro')

Loading Definitions Directly
----------------------------

``load_splash_definition()`` accepts a JSON file, a definition folder, or a
collection folder such as ``assets/splashes``. If the collection contains more
than one definition, pass ``name=`` to choose the one you want:

.. code-block:: python

   from inspyre_splash import load_splash_definition

   definition = load_splash_definition(
       'src/your_app/assets/splashes',
       name='intro',
   )

JSON Schema
-----------

The JSON format intentionally mirrors the existing Python constructors. Window
options are placed under ``splash``. Layers are rendered in order, with earlier
layers behind later layers.

.. code-block:: json

   {
     "name": "intro",
     "splash": {
       "width": 700,
       "height": 700,
       "transparent": true,
       "stay_on_top": true
     },
     "layers": [
       {
         "type": "image",
         "path": "glow.png",
         "scale": 1.15,
         "position": "center"
       },
       {
         "type": "animated_image",
         "path": "transparent_splash.webp",
         "loops": null,
         "scale": 1.0,
         "position": "center"
       },
       {
         "type": "text_sequence",
         "font_family": "Segoe UI",
         "font_size": 34,
         "color": "#ffffff",
         "x": 70,
         "y": 565,
         "background_color": "#111827",
         "background_opacity": 0.62,
         "shadow_color": "#000000",
         "shadow_opacity": 0.7,
         "loops": null,
         "entries": [
           {"text": "TAYLOR SUITE", "effect": "wipe_in"},
           {"text": "Loading modules...", "effect": {"type": "fly_in", "direction": "bottom"}},
           {"text": "Almost there...", "effect": {"type": "typewriter", "speed_ms": 42}},
           {"text": "READY", "effect": "explode_in"}
         ]
       }
     ]
   }

Relative ``path`` and ``custom_font_path`` values are resolved from the folder
containing the JSON file, so each discovered animation can be self-contained.
