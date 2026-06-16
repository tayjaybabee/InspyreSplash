Development
===========

.. contents:: On this page
   :local:
   :depth: 2

Setting Up the Contributor Environment
--------------------------------------

InspyreSplash uses Poetry for dependency and environment management. Install
the full development environment with:

.. code-block:: powershell

   poetry install --with dev --no-interaction

Running Tests
-------------

Use Qt's offscreen platform for automated tests that create widgets:

.. code-block:: powershell

   $env:QT_QPA_PLATFORM = 'offscreen'
   poetry run python -m unittest discover -s tests

Compile the source tree, tests, examples, and docs support files:

.. code-block:: powershell

   poetry run python -m compileall src tests examples docs

GUI Development Notes
---------------------

When changing the PySide6 runtime:

- Keep ``Splash`` construction and Qt widget work on the main thread.
- Keep ``Splash.run()``, ``Splash.run_until()``, and ``Splash.start_until()`` on the main thread.
- Use ``Splash.stop()`` for worker-thread shutdown requests because it queues the exit request back onto Qt's thread.
- Prefer targeted regression tests for context-manager behavior, non-blocking startup, cancellation, and layer rendering state.

Interactive Runtime Notes
-------------------------

``run_until()`` is the blocking app-startup helper. It runs work on a worker
thread and keeps Qt's event loop active until the work finishes.

``start_until()`` is the prompt-friendly helper. It returns a ``SplashTask``
handle immediately and supports cooperative cancellation through a
``threading.Event``.

Building Sphinx Documentation
-----------------------------

Sphinx and Read the Docs dependencies live in the Poetry ``docs`` group:

.. code-block:: powershell

   poetry install --with docs --no-interaction
   poetry run sphinx-build -W -b html docs docs/_build/local-html

Read the Docs installs the same ``docs`` group and builds from ``docs/conf.py``.

Building Distributions
----------------------

Build the wheel and source distribution with:

.. code-block:: powershell

   poetry build

The build backend is Hatchling and the shipped package lives under
``src/inspyre_splash``.
