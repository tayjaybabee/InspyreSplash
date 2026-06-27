"""Splash asset discovery and JSON definition behavior."""

from __future__ import annotations

import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from inspyre_splash.assets import (  # noqa: E402
    AUTO_DISCOVERY_ENV,
    auto_discovery_enabled,
    configure_auto_discovery,
    discover_splash_definitions,
    load_splash_definition,
)


class SplashAssetDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        configure_auto_discovery(True)
        os.environ.pop(AUTO_DISCOVERY_ENV, None)

    def tearDown(self) -> None:
        configure_auto_discovery(True)
        os.environ.pop(AUTO_DISCOVERY_ENV, None)

    def test_loads_definition_from_animation_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / 'splash' / 'intro'
            config_dir.mkdir(parents=True)
            (config_dir / 'splash.json').write_text(
                '{"name":"intro","splash":{"width":320},"layers":[]}',
                encoding='utf-8',
            )

            definition = load_splash_definition(config_dir)

        self.assertEqual(definition.name, 'intro')
        self.assertEqual(definition.splash_options, {'width': 320})
        self.assertEqual(definition.layers, [])

    def test_loads_single_definition_from_splashes_collection(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            collection_dir = Path(temp_dir) / 'assets' / 'splashes'
            config_dir = collection_dir / 'intro'
            config_dir.mkdir(parents=True)
            (config_dir / 'splash.json').write_text(
                '{"name":"intro","splash":{"width":700},"layers":[]}',
                encoding='utf-8',
            )

            definition = load_splash_definition(collection_dir)

        self.assertEqual(definition.name, 'intro')
        self.assertEqual(definition.config_path.name, 'splash.json')
        self.assertEqual(definition.splash_options, {'width': 700})

    def test_loads_named_definition_from_splashes_collection(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            collection_dir = Path(temp_dir) / 'assets' / 'splashes'
            intro_dir = collection_dir / 'intro'
            updater_dir = collection_dir / 'updater'
            intro_dir.mkdir(parents=True)
            updater_dir.mkdir(parents=True)
            (intro_dir / 'splash.json').write_text(
                '{"name":"intro","layers":[]}',
                encoding='utf-8',
            )
            (updater_dir / 'splash.json').write_text(
                '{"name":"updater","layers":[]}',
                encoding='utf-8',
            )

            definition = load_splash_definition(collection_dir, name='intro')

        self.assertEqual(definition.name, 'intro')
        self.assertEqual(definition.asset_root.name, 'intro')

    def test_collection_folder_requires_name_when_multiple_definitions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            collection_dir = Path(temp_dir) / 'assets' / 'splashes'
            for name in ('intro', 'updater'):
                config_dir = collection_dir / name
                config_dir.mkdir(parents=True)
                (config_dir / 'splash.json').write_text(
                    f'{{"name":"{name}","layers":[]}}',
                    encoding='utf-8',
                )

            with self.assertRaisesRegex(ValueError, 'Pass name='):
                load_splash_definition(collection_dir)

    def test_discovers_package_and_user_data_definitions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            package_dir = root / 'demo_app'
            package_config_dir = package_dir / 'splash' / 'package-intro'
            user_data_dir = root / 'user-data'
            user_config_dir = user_data_dir / 'splashes' / 'custom-intro'
            package_config_dir.mkdir(parents=True)
            user_config_dir.mkdir(parents=True)
            (package_dir / '__init__.py').write_text('', encoding='utf-8')
            (package_config_dir / 'splash.json').write_text(
                '{"name":"package-intro","layers":[]}',
                encoding='utf-8',
            )
            (user_config_dir / 'splash.json').write_text(
                '{"name":"custom-intro","layers":[]}',
                encoding='utf-8',
            )

            sys.path.insert(0, str(root))
            try:
                with patch('inspyre_splash.assets.PlatformDirs') as platform_dirs:
                    platform_dirs.return_value.user_data_path = user_data_dir
                    definitions = discover_splash_definitions('demo_app')
            finally:
                sys.path.remove(str(root))
                sys.modules.pop('demo_app', None)

        self.assertEqual([definition.name for definition in definitions], ['package-intro', 'custom-intro'])

    def test_infers_calling_package(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            package_dir = root / 'caller_app'
            config_dir = package_dir / 'splash' / 'intro'
            config_dir.mkdir(parents=True)
            (package_dir / '__init__.py').write_text('', encoding='utf-8')
            (package_dir / 'loader.py').write_text(
                dedent(
                    '''
                    from inspyre_splash.assets import discover_splash_definitions

                    def get_definitions():
                        return discover_splash_definitions(search_user_data=False)
                    '''
                ),
                encoding='utf-8',
            )
            (config_dir / 'splash.json').write_text(
                '{"name":"intro","layers":[]}',
                encoding='utf-8',
            )

            sys.path.insert(0, str(root))
            try:
                from caller_app.loader import get_definitions

                definitions = get_definitions()
            finally:
                sys.path.remove(str(root))
                sys.modules.pop('caller_app.loader', None)
                sys.modules.pop('caller_app', None)

        self.assertEqual([definition.name for definition in definitions], ['intro'])

    def test_discovers_cwd_source_package_when_no_calling_package_exists(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            package_dir = root / 'src' / 'demo_app'
            config_dir = package_dir / 'assets' / 'splashes' / 'intro'
            config_dir.mkdir(parents=True)
            (package_dir / '__init__.py').write_text('', encoding='utf-8')
            (config_dir / 'splash.json').write_text(
                '{"name":"intro","layers":[]}',
                encoding='utf-8',
            )

            previous_cwd = Path.cwd()
            os.chdir(root)
            try:
                with patch('inspyre_splash.assets._resolve_package', return_value=None):
                    definitions = discover_splash_definitions(
                        name='intro',
                        search_user_data=False,
                    )
            finally:
                os.chdir(previous_cwd)

        self.assertEqual([definition.name for definition in definitions], ['intro'])

    def test_discovers_directly_run_package_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            package_dir = root / 'src' / 'demo_app'
            config_dir = package_dir / 'assets' / 'splashes' / 'intro'
            config_dir.mkdir(parents=True)
            (package_dir / '__init__.py').write_text('', encoding='utf-8')
            (package_dir / 'splash_runner.py').write_text(
                dedent(
                    '''
                    from inspyre_splash.assets import discover_splash_definitions

                    RESULT = discover_splash_definitions(
                        name='intro',
                        search_cwd=False,
                        search_user_data=False,
                    )
                    '''
                ),
                encoding='utf-8',
            )
            (config_dir / 'splash.json').write_text(
                '{"name":"intro","layers":[]}',
                encoding='utf-8',
            )

            with patch('inspyre_splash.assets._resolve_package', return_value=None):
                namespace = runpy.run_path(
                    str(package_dir / 'splash_runner.py'),
                    run_name='__main__',
                )

        definitions = namespace['RESULT']
        self.assertEqual([definition.name for definition in definitions], ['intro'])

    def test_auto_discovery_can_be_disabled_programmatically_or_by_environment(self) -> None:
        configure_auto_discovery(False)
        self.assertFalse(auto_discovery_enabled())

        os.environ[AUTO_DISCOVERY_ENV] = '1'
        self.assertTrue(auto_discovery_enabled())

        os.environ[AUTO_DISCOVERY_ENV] = 'off'
        self.assertFalse(auto_discovery_enabled())


if __name__ == '__main__':
    unittest.main()
