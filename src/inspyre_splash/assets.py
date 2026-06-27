"""Discovery and JSON loading for package-provided splash assets."""

from __future__ import annotations

import inspect
import json
import os
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from platformdirs import PlatformDirs

AUTO_DISCOVERY_ENV = 'INSPYRE_SPLASH_AUTO_DISCOVERY'
CONFIG_FILENAMES = ('inspyre-splash.json', 'inspyre_splash.json', 'splash.json')
DEFAULT_ASSET_DIRS = ('splash', 'splashes', 'assets/splash', 'assets/splashes')

_FALSE_VALUES = {'0', 'false', 'no', 'off', 'disabled'}
_TRUE_VALUES = {'1', 'true', 'yes', 'on', 'enabled'}
_AUTO_DISCOVERY_ENABLED = True
_IGNORED_CALLER_MODULES = {'IPython', 'debugpy', 'prompt_toolkit', 'ptpython', 'pydevd'}

_SPLASH_KWARGS = {'width', 'height', 'transparent', 'stay_on_top'}
_LAYER_TYPE_ALIASES = {
    'image': 'image',
    'static': 'image',
    'static_image': 'image',
    'png': 'image',
    'jpg': 'image',
    'jpeg': 'image',
    'animated': 'animated_image',
    'animation': 'animated_image',
    'animated_image': 'animated_image',
    'gif': 'animated_image',
    'apng': 'animated_image',
    'webp': 'animated_image',
    'text': 'text_sequence',
    'text_sequence': 'text_sequence',
    'typography': 'text_sequence',
}
_EFFECT_ALIASES = {
    'explode': 'explode_in',
    'explode_in': 'explode_in',
    'fade': 'fade_in',
    'fade_in': 'fade_in',
    'fly': 'fly_in',
    'fly_in': 'fly_in',
    'type': 'typewriter',
    'typewriter': 'typewriter',
    'wipe': 'wipe_in',
    'wipe_in': 'wipe_in',
}


@dataclass(frozen=True)
class SplashDefinition:
    """Loaded splash JSON and the folder its relative assets live in.

    Attributes:
        name: Human-friendly definition name. Defaults to the config folder name.
        config_path: Path to the JSON definition file.
        asset_root: Directory used to resolve relative image and font paths.
        splash_options: Keyword arguments for :class:`inspyre_splash.Splash`.
        layers: Raw layer definitions from the JSON file.
        raw: Full parsed JSON object for callers that want custom metadata.
    """

    name: str
    config_path: Path
    asset_root: Path
    splash_options: dict[str, Any]
    layers: list[dict[str, Any]]
    raw: dict[str, Any]


def configure_auto_discovery(enabled: bool) -> None:
    """Enable or disable automatic splash asset discovery for future calls."""
    global _AUTO_DISCOVERY_ENABLED
    _AUTO_DISCOVERY_ENABLED = bool(enabled)


def auto_discovery_enabled(override: bool | None = None) -> bool:
    """Return whether automatic discovery should run for this call."""
    if override is not None:
        return bool(override)

    env_value = os.environ.get(AUTO_DISCOVERY_ENV)
    if env_value is not None:
        normalized = env_value.strip().lower()
        if normalized in _FALSE_VALUES:
            return False
        if normalized in _TRUE_VALUES:
            return True

    return _AUTO_DISCOVERY_ENABLED


def discover_splash_definitions(
    package: str | ModuleType | None = None,
    *,
    name: str | None = None,
    enabled: bool | None = None,
    search_package_dir: bool = True,
    search_cwd: bool = True,
    search_user_data: bool = True,
    appauthor: str | None = None,
) -> list[SplashDefinition]:
    """Find splash JSON definitions for a host package.

    When ``package`` is omitted, the caller's top-level package is inferred from
    the call stack. If that is not possible, discovery searches the current
    working directory and source-layout package folders for interactive sessions.
    Discovery is enabled by default, but can be disabled with ``enabled=False``,
    :func:`configure_auto_discovery`, or the ``INSPYRE_SPLASH_AUTO_DISCOVERY=0``
    environment flag.
    """
    if not auto_discovery_enabled(enabled):
        return []

    host_package = _resolve_package(package)
    definitions: list[SplashDefinition] = []
    seen: set[Path] = set()
    if host_package is None:
        roots = _stack_package_roots()
        if search_cwd:
            roots.extend(_cwd_search_roots())
        roots = _unique_paths(roots)
    else:
        roots = _search_roots(
            host_package,
            search_package_dir=search_package_dir,
            search_user_data=search_user_data,
            appauthor=appauthor,
        )

    for root in roots:
        for config_path in _iter_config_paths(root):
            resolved = config_path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            definition = load_splash_definition(resolved)
            if name is None or _definition_matches(definition, name):
                definitions.append(definition)

    return definitions


def load_splash_definition(path: str | Path | None = None, *, name: str | None = None) -> SplashDefinition:
    """Load and validate a splash JSON definition file or config directory."""
    if path is None:
        definitions = discover_splash_definitions(name=name)
        if not definitions:
            label = f' named {name!r}' if name is not None else ''
            msg = f'Could not discover a splash definition{label}.'
            raise FileNotFoundError(msg)
        if name is None and len(definitions) > 1:
            raise ValueError(_multiple_definitions_message(Path.cwd(), definitions))
        return definitions[0]

    config_path = _resolve_config_path(path, name=name)
    return _load_splash_config(config_path)


def _load_splash_config(config_path: Path) -> SplashDefinition:
    try:
        with config_path.open('r', encoding='utf-8') as config_file:
            data = json.load(config_file)
    except json.JSONDecodeError as exc:
        msg = f'Invalid splash JSON in {config_path}: {exc}'
        raise ValueError(msg) from exc

    if not isinstance(data, dict):
        msg = f'Splash definition must be a JSON object: {config_path}'
        raise ValueError(msg)

    splash_options = _extract_splash_options(data, config_path)
    layers = data.get('layers', [])
    if not isinstance(layers, list):
        msg = f'Splash definition "layers" must be a list: {config_path}'
        raise ValueError(msg)
    for layer in layers:
        if not isinstance(layer, dict):
            msg = f'Every splash layer must be a JSON object: {config_path}'
            raise ValueError(msg)

    name = data.get('name') or config_path.parent.name
    if not isinstance(name, str):
        msg = f'Splash definition "name" must be a string when provided: {config_path}'
        raise ValueError(msg)

    return SplashDefinition(
        name=name,
        config_path=config_path,
        asset_root=config_path.parent,
        splash_options=splash_options,
        layers=layers,
        raw=data,
    )


def auto_splash(
    package: str | ModuleType | None = None,
    *,
    name: str | None = None,
    enabled: bool | None = None,
    search_package_dir: bool = True,
    search_cwd: bool = True,
    search_user_data: bool = True,
    appauthor: str | None = None,
):
    """Build the first discovered splash for a host package, or return ``None``.

    The returned object is a normal :class:`inspyre_splash.Splash` with all
    configured layers already attached. Call ``show()``, ``run()``, or
    ``run_until(...)`` exactly as you would with a manually composed splash.
    """
    definitions = discover_splash_definitions(
        package,
        name=name,
        enabled=enabled,
        search_package_dir=search_package_dir,
        search_cwd=search_cwd,
        search_user_data=search_user_data,
        appauthor=appauthor,
    )
    if not definitions:
        return None
    return build_splash(definitions[0])


def build_splash(definition_or_path: SplashDefinition | str | Path):
    """Build a :class:`inspyre_splash.Splash` from a loaded definition or JSON path."""
    definition = (
        definition_or_path
        if isinstance(definition_or_path, SplashDefinition)
        else load_splash_definition(definition_or_path)
    )

    from inspyre_splash.splash import Splash

    splash = Splash(**definition.splash_options)
    for layer_definition in definition.layers:
        splash.add_layer(_build_layer(layer_definition, definition.asset_root))
    return splash


def _search_roots(
    package: ModuleType,
    *,
    search_package_dir: bool,
    search_user_data: bool,
    appauthor: str | None,
) -> list[Path]:
    roots: list[Path] = []
    package_root = _package_root(package)
    if search_package_dir and package_root is not None:
        roots.append(package_root)

    if search_user_data:
        appname = _package_app_name(package)
        roots.append(PlatformDirs(appname=appname, appauthor=appauthor).user_data_path)

    return roots


def _cwd_search_roots() -> list[Path]:
    cwd = Path.cwd().resolve()
    roots = [cwd]

    for parent in (cwd, cwd / 'src'):
        if not parent.is_dir():
            continue
        for package_dir in sorted(parent.iterdir(), key=lambda path: path.name.lower()):
            if not package_dir.is_dir():
                continue
            if (package_dir / '__init__.py').is_file():
                roots.append(package_dir.resolve())

    return _unique_paths(roots)


def _stack_package_roots() -> list[Path]:
    roots: list[Path] = []
    for frame_info in inspect.stack()[2:]:
        path = Path(frame_info.filename).expanduser()
        if not path.is_file():
            continue
        package_root = _package_root_from_file(path)
        if package_root is not None:
            roots.append(package_root)
    return _unique_paths(roots)


def _package_root_from_file(path: Path) -> Path | None:
    current = path.resolve().parent
    package_root = None
    while (current / '__init__.py').is_file():
        package_root = current
        current = current.parent
    return package_root


def _iter_config_paths(root: Path) -> Iterable[Path]:
    if not root.exists():
        return

    yield from _iter_direct_config_paths(root)

    for relative_dir in DEFAULT_ASSET_DIRS:
        asset_dir = root / relative_dir
        if not asset_dir.is_dir():
            continue

        yield from _iter_collection_config_paths(asset_dir)


def _iter_direct_config_paths(directory: Path) -> Iterable[Path]:
    for filename in CONFIG_FILENAMES:
        config_path = directory / filename
        if config_path.is_file():
            yield config_path


def _iter_collection_config_paths(directory: Path) -> Iterable[Path]:
    yield from _iter_direct_config_paths(directory)
    for child in sorted(directory.iterdir(), key=lambda path: path.name.lower()):
        if child.is_dir():
            yield from _iter_direct_config_paths(child)


def _resolve_config_path(path: str | Path, *, name: str | None = None) -> Path:
    resolved = Path(path).expanduser().resolve()
    if resolved.is_dir():
        direct_candidates = list(_iter_direct_config_paths(resolved))
        if name is None and direct_candidates:
            return direct_candidates[0]

        candidates = _unique_paths([*direct_candidates, *_iter_collection_config_paths(resolved)])
        if name is not None:
            for candidate in candidates:
                definition = _load_splash_config(candidate)
                if _definition_matches(definition, name):
                    return candidate
            msg = f'Could not find splash config named {name!r} in directory: {resolved}'
            if candidates:
                msg = f'{msg}. Available definitions: {_definition_names(candidates)}'
            raise FileNotFoundError(msg)

        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            raise ValueError(_multiple_config_paths_message(resolved, candidates))

        msg = f'Could not find a splash config in directory: {resolved}'
        raise FileNotFoundError(msg)
    if not resolved.is_file():
        msg = f'Could not find splash config: {resolved}'
        raise FileNotFoundError(msg)
    if name is not None:
        definition = _load_splash_config(resolved)
        if not _definition_matches(definition, name):
            msg = f'Splash config {resolved} does not match requested name {name!r}'
            raise FileNotFoundError(msg)
    return resolved


def _unique_paths(paths: Iterable[Path]) -> list[Path]:
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(resolved)
    return unique


def _definition_names(config_paths: list[Path]) -> str:
    definitions = [_load_splash_config(config_path) for config_path in config_paths]
    return ', '.join(sorted(definition.name for definition in definitions))


def _multiple_config_paths_message(root: Path, config_paths: list[Path]) -> str:
    names = _definition_names(config_paths)
    return (
        f'Found multiple splash definitions in {root}: {names}. '
        'Pass name=... or the specific definition folder.'
    )


def _multiple_definitions_message(root: Path, definitions: list[SplashDefinition]) -> str:
    names = ', '.join(sorted(definition.name for definition in definitions))
    return (
        f'Found multiple splash definitions from {root}: {names}. '
        'Pass name=... to choose one.'
    )


def _extract_splash_options(data: dict[str, Any], config_path: Path) -> dict[str, Any]:
    splash_data = data.get('splash', {})
    if splash_data is None:
        splash_data = {}
    if not isinstance(splash_data, dict):
        msg = f'Splash definition "splash" must be an object: {config_path}'
        raise ValueError(msg)

    options: dict[str, Any] = {}
    for key in _SPLASH_KWARGS:
        if key in data:
            options[key] = data[key]
        if key in splash_data:
            options[key] = splash_data[key]
    return options


def _build_layer(layer_definition: dict[str, Any], asset_root: Path):
    layer_type = _normalize_layer_type(layer_definition.get('type') or layer_definition.get('kind'))
    if layer_type == 'image':
        return _build_image_layer(layer_definition, asset_root, animated=False)
    if layer_type == 'animated_image':
        return _build_image_layer(layer_definition, asset_root, animated=True)
    if layer_type == 'text_sequence':
        return _build_text_layer(layer_definition, asset_root)

    msg = f'Unsupported splash layer type: {layer_definition.get("type")!r}'
    raise ValueError(msg)


def _build_image_layer(layer_definition: dict[str, Any], asset_root: Path, *, animated: bool):
    path = _layer_path(layer_definition, asset_root)
    kwargs = _clean_kwargs(
        layer_definition,
        exclude={'type', 'kind', 'path', 'file', 'src', 'image'},
    )
    if animated:
        from inspyre_splash.layers import AnimatedImageLayer

        return AnimatedImageLayer(path, **kwargs)

    from inspyre_splash.layers import ImageLayer

    return ImageLayer(path, **kwargs)


def _build_text_layer(layer_definition: dict[str, Any], asset_root: Path):
    from inspyre_splash.layers import TextSequenceLayer

    kwargs = _clean_kwargs(layer_definition, exclude={'type', 'kind', 'entries'})
    if 'custom_font_path' in kwargs and kwargs['custom_font_path'] is not None:
        kwargs['custom_font_path'] = _resolve_asset_path(asset_root, kwargs['custom_font_path'])
    kwargs['entries'] = [_parse_text_entry(entry) for entry in layer_definition.get('entries', [])]
    return TextSequenceLayer(**kwargs)


def _parse_text_entry(entry: Any) -> tuple[str, object]:
    if isinstance(entry, str):
        return entry, _build_effect('fade_in')

    if isinstance(entry, list | tuple) and len(entry) == 2:
        text, effect = entry
        if not isinstance(text, str):
            msg = f'Text sequence entry text must be a string: {entry!r}'
            raise ValueError(msg)
        return text, _build_effect(effect)

    if isinstance(entry, dict):
        text = entry.get('text')
        if not isinstance(text, str):
            msg = f'Text sequence entry must include string "text": {entry!r}'
            raise ValueError(msg)
        effect = entry.get('effect', entry.get('animation', 'fade_in'))
        return text, _build_effect(effect)

    msg = f'Unsupported text sequence entry: {entry!r}'
    raise ValueError(msg)


def _build_effect(effect_definition: Any) -> object:
    if isinstance(effect_definition, str):
        effect_type = effect_definition
        kwargs: dict[str, Any] = {}
    elif isinstance(effect_definition, dict):
        effect_type = effect_definition.get('type') or effect_definition.get('name')
        kwargs = _clean_kwargs(effect_definition, exclude={'type', 'name'})
    else:
        msg = f'Unsupported text effect definition: {effect_definition!r}'
        raise ValueError(msg)

    normalized = _normalize_effect_type(effect_type)
    from inspyre_splash.effects import ExplodeIn, FadeIn, FlyIn, Typewriter, WipeIn

    effect_classes = {
        'explode_in': ExplodeIn,
        'fade_in': FadeIn,
        'fly_in': FlyIn,
        'typewriter': Typewriter,
        'wipe_in': WipeIn,
    }
    return effect_classes[normalized](**kwargs)


def _layer_path(layer_definition: dict[str, Any], asset_root: Path) -> Path:
    raw_path = (
        layer_definition.get('path')
        or layer_definition.get('file')
        or layer_definition.get('src')
        or layer_definition.get('image')
    )
    if not isinstance(raw_path, str):
        msg = f'Image splash layers require a string path: {layer_definition!r}'
        raise ValueError(msg)
    return _resolve_asset_path(asset_root, raw_path)


def _resolve_asset_path(asset_root: Path, raw_path: str | Path) -> Path:
    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        path = asset_root / path
    return path.resolve()


def _clean_kwargs(data: dict[str, Any], *, exclude: set[str]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key not in exclude}


def _normalize_layer_type(raw_layer_type: Any) -> str:
    if not isinstance(raw_layer_type, str):
        msg = f'Splash layer requires a string "type": {raw_layer_type!r}'
        raise ValueError(msg)
    normalized = raw_layer_type.strip().lower().replace('-', '_')
    try:
        return _LAYER_TYPE_ALIASES[normalized]
    except KeyError as exc:
        msg = f'Unsupported splash layer type: {raw_layer_type!r}'
        raise ValueError(msg) from exc


def _normalize_effect_type(raw_effect_type: Any) -> str:
    if not isinstance(raw_effect_type, str):
        msg = f'Text effect requires a string "type": {raw_effect_type!r}'
        raise ValueError(msg)
    normalized = raw_effect_type.strip().lower().replace('-', '_')
    try:
        return _EFFECT_ALIASES[normalized]
    except KeyError as exc:
        msg = f'Unsupported text effect type: {raw_effect_type!r}'
        raise ValueError(msg) from exc


def _definition_matches(definition: SplashDefinition, name: str) -> bool:
    normalized = name.strip().lower()
    return normalized in {
        definition.name.lower(),
        definition.asset_root.name.lower(),
        definition.config_path.stem.lower(),
    }


def _resolve_package(package: str | ModuleType | None) -> ModuleType | None:
    if isinstance(package, ModuleType):
        return _top_level_module(package)
    if isinstance(package, str):
        return import_module(package.split('.', 1)[0])
    return _caller_package()


def _caller_package() -> ModuleType | None:
    for frame_info in inspect.stack()[2:]:
        module = inspect.getmodule(frame_info.frame)
        if module is None:
            continue
        name = module.__name__
        if name == __name__ or name.startswith('inspyre_splash.'):
            continue
        if name == '__main__':
            continue
        if _ignored_caller_module(name):
            continue
        return _top_level_module(module)
    return None


def _ignored_caller_module(module_name: str) -> bool:
    top_level_name = module_name.split('.', 1)[0]
    return top_level_name in _IGNORED_CALLER_MODULES


def _top_level_module(module: ModuleType) -> ModuleType:
    top_level_name = module.__name__.split('.', 1)[0]
    return import_module(top_level_name)


def _package_root(package: ModuleType) -> Path | None:
    spec = getattr(package, '__spec__', None)
    if spec is not None and spec.submodule_search_locations:
        return Path(next(iter(spec.submodule_search_locations))).resolve()

    package_file = getattr(package, '__file__', None)
    if package_file is None:
        return None
    return Path(package_file).resolve().parent


def _package_app_name(package: ModuleType) -> str:
    return package.__name__.split('.', 1)[0]
