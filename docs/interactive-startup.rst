Interactive Startup
===================

Use :meth:`inspyre_splash.Splash.start_until` for prompts, notebooks, IPython,
and ptipython sessions where the splash should appear while your prompt remains
usable.

Why ``start_until()``
---------------------

``Splash.run()`` starts Qt's blocking event loop. That is correct for normal app
startup, but it takes the prompt away in an interactive session.

``start_until()`` shows the splash, starts your callable on a worker thread, and
returns a :class:`inspyre_splash.SplashTask` handle immediately.

.. code-block:: python

   from pathlib import Path
   from time import sleep

   from inspyre_splash import Splash
   from inspyre_splash.layers import ImageLayer


   def load_application(seconds: int, cancel_event):
       for _ in range(seconds):
           if cancel_event.is_set():
               return 'cancelled'
           sleep(1)
       return 'loaded'


   splash = Splash(width=900, height=900, transparent=True, stay_on_top=True)
   splash.add_layer(ImageLayer(Path('assets/splash.png'), position='center'))

   task = splash.start_until(load_application, 5, cancel_kwarg='cancel_event')

IPython and ptipython
---------------------

In IPython, enable Qt integration before starting the splash:

.. code-block:: python

   %gui qt

``start_until()`` also attempts to enable the IPython Qt input hook by default.
If your shell already manages Qt integration, pass ``enable_ipython_gui=False``.

Keep ``splash`` and ``task`` assigned until the work finishes. Do not place
``start_until()`` inside ``with Splash(...)`` because leaving the context closes
the splash.

Task Handle
-----------

The returned :class:`inspyre_splash.SplashTask` exposes the worker state:

- ``task.running()`` returns whether the worker thread is active.
- ``task.done()`` returns whether the worker has finished.
- ``task.cancelled()`` returns whether cancellation was requested.
- ``task.wait(timeout)`` waits for completion and can pump Qt events on the main thread.
- ``task.result(timeout)`` returns the worker result or raises the worker exception.
- ``task.exception(timeout)`` returns the worker exception without raising it.
- ``task.process_events()`` manually processes one Qt event pass from the main thread.

Cooperative Cancellation
------------------------

Cancellation is cooperative. ``task.cancel()`` sets the task's
``threading.Event`` and optionally closes the splash, but your worker callable
must check that event and return.

.. code-block:: python

   task.cancel()
   task.result(1.0)

You can own the cancellation event yourself by passing it as a positional or
keyword argument. ``start_until()`` will reuse it as the task cancellation event.

.. code-block:: python

   from threading import Event

   event = Event()
   task = splash.start_until(load_application, 5, event)

   event.set()
   # or:
   task.cancel()

Guarded Blocking Path
---------------------

Do not call ``splash.run()`` after ``start_until()``. ``run()`` is the blocking
event-loop path, and InspyreSplash raises a readable error when it detects that
misuse.
