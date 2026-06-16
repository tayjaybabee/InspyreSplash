Quick Start
===========

This guide covers installing InspyreSplash from source and showing a basic
layered splash window.

Prerequisites
-------------

- Python 3.11 through Python 3.14.
- Poetry for contributor installs.
- A desktop environment that can create PySide6 windows.

Install From Source
-------------------

From the repository root:

.. code-block:: powershell

   poetry install

For an editable pip install:

.. code-block:: powershell

   python -m pip install -e .

Smoke-test the public import:

.. code-block:: powershell

   poetry run python -c "from inspyre_splash import Splash; print(Splash.__name__)"

Create a Basic Splash
---------------------

Use :class:`inspyre_splash.Splash` as the top-level window controller. Layers
are added in render order: the first layer sits behind later layers.

.. code-block:: python

   from pathlib import Path

   from inspyre_splash import Splash
   from inspyre_splash.layers import AnimatedImageLayer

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
   splash.run()

Use a Context Manager
---------------------

The context manager is a cleanup boundary. Leaving the block stops all layers
and closes the splash widget.

.. code-block:: python

   with Splash(width=700, height=700) as splash:
       splash.add_layer(AnimatedImageLayer(Path('assets/transparent_splash.webp')))
       splash.close_after_ms(5000)
       splash.show()
       splash.run()

Run Startup Work
----------------

Use :meth:`inspyre_splash.Splash.run_until` when startup work should run while
the splash stays animated. The callable runs on a worker thread, the Qt event
loop stays active, and the splash closes when the callable returns.

.. code-block:: python

   def load_application():
       return build_main_window()


   with Splash(width=700, height=700) as splash:
       splash.add_layer(AnimatedImageLayer(Path('assets/transparent_splash.webp')))
       main_window = splash.run_until(load_application)
       splash.finish(main_window)
       splash.run()

Close or Exit Later
-------------------

Use :meth:`inspyre_splash.Splash.close_after_ms` when only the widget should
close after a delay. Use :meth:`inspyre_splash.Splash.exit_after_ms` when the
delay should also make ``splash.run()`` return.

When work completes in another thread, call :meth:`inspyre_splash.Splash.stop`.
It queues shutdown back onto Qt's main thread.

Leave a Context Immediately
---------------------------

For synchronous code inside a ``with Splash(...)`` block, use
:meth:`inspyre_splash.Splash.leave` to close the splash and leave the context
immediately.

.. code-block:: python

   with Splash(width=700, height=700) as splash:
       splash.show()

       if startup_failed:
           splash.leave()

       splash.run()

Use ``leave()`` from normal Python control flow. Use
:meth:`inspyre_splash.Splash.exit` from Qt callbacks, because exceptions raised
inside Qt callbacks do not reliably unwind the Python context manager.
