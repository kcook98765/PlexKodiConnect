"""Test the PKC JSON handoff without a Kodi runtime or a Plex server."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch


class RecordingListItem:
    def __init__(self, label, label2, path, offscreen):
        self.path = path
        self.streams = []
        self.subtitles = []

    def addStreamInfo(self, cType, dictionary):
        if not isinstance(dictionary, dict):
            raise TypeError('expected a stream dictionary')
        self.streams.append((cType, dictionary))

    def setSubtitles(self, paths):
        self.subtitles = paths


class TransferTests(unittest.TestCase):
    def setUp(self):
        xbmc = ModuleType('xbmc')
        xbmc.getInfoLabel = lambda _: '22.0-RC2'
        xbmcgui = ModuleType('xbmcgui')
        xbmcgui.Window = lambda _: object()
        xbmcgui.ListItem = RecordingListItem
        path = Path(__file__).resolve().parents[1] / 'resources/lib/transfer.py'
        spec = spec_from_file_location('pkc_transfer_under_test', path)
        self.transfer = module_from_spec(spec)
        with patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': xbmcgui}):
            spec.loader.exec_module(self.transfer)

    def round_trip(self, *streams, subtitles=()):
        source = self.transfer.PKCListItem(path='/synthetic/movie.mp4')
        for kind, values in streams:
            source.addStreamInfo(kind, values)
        source.setSubtitles(subtitles)
        wire = json.loads(json.dumps(self.transfer.serialize(source)))
        return self.transfer.de_serialize(wire)

    def test_empty_subtitle_list_keeps_video_and_audio(self):
        video = {'width': 1280, 'aspect': 1.78, 'hdr': None}
        audio = {'codec': 'aac', 'channels': 2}
        result = self.round_trip(('video', video), ('audio', audio), ('subtitle', []))
        self.assertEqual(result.path, '/synthetic/movie.mp4')
        self.assertEqual(result.streams, [('video', video), ('audio', audio)])

    def test_single_dictionary_and_single_track_list(self):
        track = {'language': 'eng'}
        external = ['/synthetic/movie.eng.srt']
        for values in (track, [track]):
            with self.subTest(values=values):
                result = self.round_trip(('subtitle', values), subtitles=external)
                self.assertEqual(result.streams, [('subtitle', track)])
                self.assertEqual(result.subtitles, external)

    def test_multiple_tracks_keep_order_and_stream_type(self):
        audio = [{'language': 'eng', 'channels': 2}, {'language': 'spa', 'channels': 6}]
        subtitles = [{'language': 'eng'}, {'language': 'spa'}]
        result = self.round_trip(('audio', audio), ('subtitle', subtitles))
        self.assertEqual(result.streams, [('audio', audio[0]), ('audio', audio[1]),
                                          ('subtitle', subtitles[0]), ('subtitle', subtitles[1])])

    def test_skips_non_dictionary_track_entries(self):
        first = {'language': 'eng'}
        second = {'language': 'spa'}
        result = self.round_trip(('subtitle', [None, first, 'broken', [], second]))
        self.assertEqual(result.streams, [('subtitle', first), ('subtitle', second)])

    def test_other_payload_shapes_keep_existing_behavior(self):
        result = self.round_trip(('subtitle', {}))
        self.assertEqual(result.streams, [('subtitle', {})])
        with self.assertRaisesRegex(TypeError, 'expected a stream dictionary'):
            self.round_trip(('subtitle', None))


if __name__ == '__main__':
    unittest.main()
