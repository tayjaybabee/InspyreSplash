Examples
========

The repository includes runnable examples under ``examples/``. Run them from
the repository root after placing the referenced assets under ``assets/``.

Basic Splash
------------

``examples/basic_splash.py`` shows one animated image layer for five seconds.

.. literalinclude:: ../examples/basic_splash.py
   :language: python
   :linenos:

Layered Typography
------------------

``examples/layered_typography.py`` combines a static image, an animated image,
and a looping text sequence.

.. literalinclude:: ../examples/layered_typography.py
   :language: python
   :linenos:

Dynamic Status
--------------

``examples/dynamic_status.py`` uses ``run_until()`` to keep the splash
responsive while a startup worker adds one-off text and appends arbitrary
messages to an animated text sequence.

.. literalinclude:: ../examples/dynamic_status.py
   :language: python
   :linenos:

Interactive Dynamic Status
--------------------------

``examples/interactive_dynamic_status.py`` uses ``start_until()`` for
IPython, ptipython, notebooks, and other prompt-friendly workflows while a
worker adds one-off text and appends animated text messages.

.. literalinclude:: ../examples/interactive_dynamic_status.py
   :language: python
   :linenos:
