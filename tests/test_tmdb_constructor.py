"""Test TMDB startup and constructor dispatch without Kodi or provider traffic."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

SOURCE = (Path(__file__).resolve().parents[1] / 'resources/lib/library_sync'
          / 'additional_metadata_tmdb.py')


def load_metadata(scraper):
    name = '_pkc_tmdb_test.library_sync.additional_metadata_tmdb'
    spec = spec_from_file_location(name, SOURCE)
    module = module_from_spec(spec)
    modules = {}
    for key in ('_pkc_tmdb_test', '_pkc_tmdb_test.library_sync', 'tmdbscraper'):
        modules[key] = ModuleType(key)
        modules[key].__path__ = []
    for key in ('plex_api', 'kodi_db', 'plex_db', 'itemtypes', 'plex_functions', 'utils', 'variables'):
        full = f'_pkc_tmdb_test.{key}'
        modules[full] = ModuleType(full)
    modules['_pkc_tmdb_test.plex_api'].API = object()
    modules['_pkc_tmdb_test.kodi_db'].KodiVideoDB = object()
    modules['_pkc_tmdb_test.plex_db'].PlexDB = object()
    modules['_pkc_tmdb_test.utils'].settings = Mock(return_value='false')
    modules['xbmcvfs'] = ModuleType('xbmcvfs')
    modules['xbmcvfs'].translatePath = Mock(return_value='/dummy-kodi-tmdb-lib')
    modules['xbmcaddon'] = ModuleType('xbmcaddon')
    modules['xbmcaddon'].Addon = Mock(return_value=Mock())
    modules['xbmcaddon'].Addon.return_value.getAddonInfo.return_value = '/dummy-kodi-tmdb'
    modules['tmdbscraper.tmdb'] = ModuleType('tmdbscraper.tmdb')
    modules['tmdbscraper.tmdb'].TMDBMovieScraper = scraper
    with patch.dict(sys.modules, modules), patch.object(sys, 'path', list(sys.path)):
        spec.loader.exec_module(module)
    return module


class Legacy:
    def __init__(self, url_settings, language, certification_country):
        self.values = url_settings, language, certification_country


class Four:
    def __init__(self, url_settings, language, certification_country, search_language=''):
        self.values = url_settings, language, certification_country, search_language


class Five:
    def __init__(self, url_settings, language, certification_country, search_language, provider=None):
        self.values = url_settings, language, certification_country, search_language, provider


class Constructor(unittest.TestCase):
    def setUp(self):
        self.settings = Mock()
        self.settings.getSettingString.side_effect = {
            'language': 'en-US', 'tmdbcertcountry': 'US', 'searchlanguage': 'en',
        }.__getitem__

    def test_legacy_three_argument_constructor(self):
        scraper = load_metadata(Legacy).get_tmdb_scraper(self.settings)
        self.assertEqual(scraper.values, (self.settings, 'en-US', 'US'))

    def test_existing_four_argument_constructor_keeps_its_default(self):
        scraper = load_metadata(Four).get_tmdb_scraper(self.settings)
        self.assertEqual(scraper.values, (self.settings, 'en-US', 'US', ''))
        self.assertEqual(self.settings.getSettingString.call_count, 2)

    def test_existing_five_argument_constructor_receives_search_language(self):
        scraper = load_metadata(Five).get_tmdb_scraper(self.settings)
        self.assertEqual(scraper.values, (self.settings, 'en-US', 'US', 'en', None))

    def test_reject_invalid_arity_and_invalid_positional_contract(self):
        def too_few(settings, language):
            raise AssertionError('Unexpected invocation')

        def keyword_only(settings, language, *, country):
            raise AssertionError('Unexpected invocation')

        for signature in (too_few, keyword_only):
            with self.subTest(branch=signature.__name__), self.assertLogs('PLEX.metadata_movies', 'ERROR'):
                with self.assertRaisesRegex(RuntimeError, 'TMDBMovieScraper api changed'):
                    load_metadata(signature)


if __name__ == '__main__':
    unittest.main()
