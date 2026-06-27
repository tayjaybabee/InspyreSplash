API Reference
=============

Top-level Package
-----------------

.. automodule:: inspyre_splash

Public exports:

- :class:`inspyre_splash.splash.Splash`
- :class:`inspyre_splash.splash.SplashExit`
- :class:`inspyre_splash.splash.SplashTask`
- :class:`inspyre_splash.assets.SplashDefinition`
- :func:`inspyre_splash.assets.auto_splash`
- :func:`inspyre_splash.assets.discover_splash_definitions`


Asset Discovery
---------------

.. automodule:: inspyre_splash.assets
   :members:
   :show-inheritance:

Splash Runtime
--------------

.. automodule:: inspyre_splash.splash
   :members:
   :undoc-members:
   :show-inheritance:
   :exclude-members: _SplashSignalBridge

Layers
------

.. automodule:: inspyre_splash.layers

Public exports:

- :class:`inspyre_splash.layers.base.Layer`
- :class:`inspyre_splash.layers.image.ImageLayer`
- :class:`inspyre_splash.layers.image.AnimatedImageLayer`
- :class:`inspyre_splash.layers.text.TextSequenceLayer`

.. automodule:: inspyre_splash.layers.base
   :members:
   :show-inheritance:

.. automodule:: inspyre_splash.layers.image
   :members:
   :show-inheritance:
   :exclude-members: _pil_to_pixmap

.. automodule:: inspyre_splash.layers.text
   :members:
   :show-inheritance:
   :exclude-members: _LayerTextLabel

Text Effects
------------

.. automodule:: inspyre_splash.effects
   :members:
   :show-inheritance:
   :exclude-members: _WipeTextWidget, _finish_label, _finish_widget

Fonts and Paths
---------------

.. automodule:: inspyre_splash.fonts
   :members:

.. automodule:: inspyre_splash.paths
   :members:
