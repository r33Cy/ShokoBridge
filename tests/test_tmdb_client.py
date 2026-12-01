import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import requests

from shokobridge.clients.tmdb import TMDbClient


class TestTMDbClient(unittest.TestCase):
    """Tests for TMDbClient caching, error handling, and secret redaction."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cache_path = os.path.join(self.temp_dir.name, "tmdb_cache.json")
        self.mock_session = MagicMock()
        self.secret_key = "super_secret_tmdb_key"

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch('shokobridge.clients.tmdb.time.sleep')
    def test_cache_hit_skips_http_request(self, mock_sleep):
        """Returns cached series data without calling TMDb or sleeping."""
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            json.dump({'series_10': {'name': 'Cached Show'}}, f)

        client = TMDbClient(self.secret_key, self.cache_path, self.mock_session)
        result = client.get_series_details(10)

        self.assertEqual(result, {'name': 'Cached Show'})
        self.mock_session.get.assert_not_called()
        mock_sleep.assert_not_called()

    @patch('shokobridge.clients.tmdb.time.sleep')
    def test_cache_miss_fetches_and_persists_round_trip(self, mock_sleep):
        """Fetches movie/season data on cache miss and persists across save_cache reloads."""
        movie_resp = MagicMock()
        movie_resp.json.return_value = {'title': 'Movie Title', 'release_date': '2024-01-01'}
        season_resp = MagicMock()
        season_resp.json.return_value = {'episodes': [{'id': 1, 'episode_number': 1}]}
        self.mock_session.get.side_effect = [movie_resp, season_resp]

        client = TMDbClient(self.secret_key, self.cache_path, self.mock_session)
        movie = client.get_movie_details(55)
        episodes = client.get_season_details(10, 1)
        client.save_cache()

        self.assertEqual(movie['title'], 'Movie Title')
        self.assertEqual(episodes, [{'id': 1, 'episode_number': 1}])
        mock_sleep.assert_called_with(0.25)

        reloaded = TMDbClient(self.secret_key, self.cache_path, self.mock_session)
        self.assertEqual(reloaded.cache['movie_55'], movie)
        self.assertEqual(reloaded.cache['season_10_1'], episodes)

    def test_corrupt_cache_json_recovers_to_empty_dict(self):
        """Starts with an empty cache if the cache file contains invalid JSON."""
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            f.write("{not valid json")

        with self.assertLogs('root', level='ERROR'):
            client = TMDbClient(self.secret_key, self.cache_path, self.mock_session)

        self.assertEqual(client.cache, {})

    @patch('shokobridge.clients.tmdb.time.sleep')
    def test_http_error_returns_defaults_and_redacts_api_key(self, mock_sleep):
        """Returns None/[] on RequestException and redacts api_key from logged errors."""
        err_url = f"https://api.themoviedb.org/3/tv/99?api_key={self.secret_key}"
        self.mock_session.get.side_effect = requests.exceptions.HTTPError(
            f"401 Client Error: Unauthorized for url: {err_url}"
        )

        client = TMDbClient(self.secret_key, self.cache_path, self.mock_session)
        with self.assertLogs('root', level='ERROR') as cm:
            series = client.get_series_details(99)
            season = client.get_season_details(99, 1)

        self.assertIsNone(series)
        self.assertEqual(season, [])
        joined_logs = "\n".join(cm.output)
        self.assertNotIn(self.secret_key, joined_logs)
        self.assertIn("api_key=REDACTED", joined_logs)
