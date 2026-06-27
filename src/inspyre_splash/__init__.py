"""Layered splash screen composition for PySide6 desktop apps."""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = [
    'AUTO_DISCOVERY_ENV',
    'CONFIG_FILENAMES',
    'DEFAULT_ASSET_DIRS',
    'Splash',
    'SplashDefinition',
    'SplashExit',
    'SplashTask',
    'auto_discovery_enabled',
    'auto_splash',
    'build_splash',
    'configure_auto_discovery',
    'discover_splash_definitions',
    'load_splash_definition',
]

_SPLASH_EXPORTS = {'Splash', 'SplashExit', 'SplashTask'}
_ASSET_EXPORTS = {
    'AUTO_DISCOVERY_ENV',
    'CONFIG_FILENAMES',
    'DEFAULT_ASSET_DIRS',
    'SplashDefinition',
    'auto_discovery_enabled',
    'auto_splash',
    'build_splash',
    'configure_auto_discovery',
    'discover_splash_definitions',
    'load_splash_definition',
}

if TYPE_CHECKING:
    from inspyre_splash.assets import (
        AUTO_DISCOVERY_ENV,
        CONFIG_FILENAMES,
        DEFAULT_ASSET_DIRS,
        SplashDefinition,
        auto_discovery_enabled,
        auto_splash,
        build_splash,
        configure_auto_discovery,
        discover_splash_definitions,
        load_splash_definition,
    )
    from inspyre_splash.splash import Splash, SplashExit, SplashTask


def __getattr__(name: str):
    """Lazily expose Qt and asset-loading helpers."""
    if name in _SPLASH_EXPORTS:
        from inspyre_splash import splash as splash_module

        value = getattr(splash_module, name)
        globals()[name] = value
        return value

    if name in _ASSET_EXPORTS:
        from inspyre_splash import assets as assets_module

        value = getattr(assets_module, name)
        globals()[name] = value
        return value

    msg = f'module {__name__!r} has no attribute {name!r}'
    raise AttributeError(msg)
