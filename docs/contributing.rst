Contributing
============

This page mirrors the repository-level ``CONTRIBUTING.md`` guide for the
published documentation.

Getting Started
---------------

1. Fork the repository on GitHub.
2. Clone your fork locally.
3. Create a branch for your work.

Development Setup
-----------------

This project uses `Poetry <https://python-poetry.org/>`_ for dependency
management and test execution.

.. code-block:: powershell

   poetry install --with dev --no-interaction

Run a basic source-checkout smoke import with:

.. code-block:: powershell

   poetry run python -c "from inspyre_splash import Splash; print(Splash.__name__)"

Run the examples from the repository root after placing the referenced image
assets under ``assets/``:

.. code-block:: powershell

   poetry run python examples/basic_splash.py
   poetry run python examples/layered_typography.py

Running Tests
-------------

Run the full test suite with Qt in offscreen mode:

.. code-block:: powershell

   $env:QT_QPA_PLATFORM = 'offscreen'
   poetry run python -m unittest discover -s tests

Compile the package, tests, examples, and documentation support files before
opening a PR:

.. code-block:: powershell

   poetry run python -m compileall src tests examples docs

When fixing a regression, add or update targeted tests in ``tests/`` so the
exact issue stays covered.

Building Documentation
----------------------

Install the docs toolchain with:

.. code-block:: powershell

   poetry install --with docs --no-interaction

Build the Sphinx site locally with:

.. code-block:: powershell

   poetry run sphinx-build -W -b html docs docs/_build/local-html

Read the Docs is configured to install the Poetry ``docs`` group and build from
``docs/conf.py``, and local Sphinx changes should be verified with the same
``sphinx-build -W`` command before pushing.

Building Python Packages
------------------------

Build the wheel and source distribution with:

.. code-block:: powershell

   poetry build

The project is packaged from ``src/inspyre_splash`` with Hatchling. Keep
``pyproject.toml``, the README, and the Sphinx documentation aligned whenever
public behavior changes.

GUI and Qt Notes
----------------

- Create ``Splash`` instances on the main Python thread.
- Keep Qt widget creation, ``Splash.show()``, ``Splash.run()``, ``Splash.run_until()``, and ``Splash.start_until()`` on the main thread.
- Use ``run_until(work, *args, **kwargs)`` for blocking startup work that should close the splash when the callable returns.
- Use ``start_until(work, *args, cancel_kwarg='cancel_event')`` for interactive IPython, ptipython, notebook, or REPL workflows where the prompt must stay live.
- Do not call ``splash.run()`` after ``start_until()``; that is the blocking event-loop path and the runtime intentionally rejects it.
- Cancellation is cooperative. Worker callables must check a supplied ``threading.Event`` or the event injected through ``cancel_kwarg``.
- Prefer ``QT_QPA_PLATFORM=offscreen`` for automated tests that create Qt widgets in headless environments.

Submitting Changes
------------------

1. Ensure the offscreen unittest command passes before opening a PR.
2. Ensure the compileall command passes.
3. Ensure the Sphinx docs build passes when documentation, examples, public APIs, or docstrings change.
4. Update documentation when user-visible behavior changes.
5. Fill in the pull request template with your testing notes if the repository has one.
6. Keep changes focused and include regression coverage for bug fixes.
