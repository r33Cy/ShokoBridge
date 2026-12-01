import unittest
from unittest.mock import MagicMock

import requests

from shokobridge.clients.shoko import ShokoClient


class TestShokoClient(unittest.TestCase):
    """Tests for ShokoClient API interactions."""

    def setUp(self):
        """Set up a ShokoClient instance with a mocked requests session."""
        self.mock_session = MagicMock()
        self.client = ShokoClient("http://test.host:8111", "test_key", self.mock_session)

    def test_get_all_file_ids_empty_library_returns_empty_list(self):
        """Returns [] when Shoko Server responds successfully with an empty file list."""
        mock_response = MagicMock()
        mock_response.json.return_value = {'List': []}
        self.mock_session.get.return_value = mock_response

        result = self.client.get_all_file_ids()

        self.assertEqual(result, [])

    def test_get_all_file_ids_http_error_returns_none(self):
        """Returns None when Shoko Server returns an HTTP/auth error such as 401 or 404."""
        for status_code in (401, 404):
            with self.subTest(status_code=status_code):
                mock_response = MagicMock()
                mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(
                    f"{status_code} Error"
                )
                self.mock_session.get.return_value = mock_response

                result = self.client.get_all_file_ids()

                self.assertIsNone(result)

    def test_get_all_file_ids_network_error_returns_none(self):
        """Returns None when fetching the file list fails with a timeout or network error."""
        self.mock_session.get.side_effect = requests.exceptions.Timeout("Request timed out")

        result = self.client.get_all_file_ids()

        self.assertIsNone(result)

    def test_get_tmdb_episode_details_returns_json_on_success(self):
        """Returns parsed TMDB episode details from Shoko API on 200 OK."""
        expected = {'ID': 789, 'ShowID': 999, 'Title': 'Ep Title', 'SeasonNumber': 1, 'EpisodeNumber': 5}
        mock_response = MagicMock()
        mock_response.json.return_value = expected
        self.mock_session.get.return_value = mock_response

        result = self.client.get_tmdb_episode_details(789)

        self.assertEqual(result, expected)
        self.mock_session.get.assert_called_once_with(
            "http://test.host:8111/api/v3/Tmdb/Episode/789",
            headers={'apikey': 'test_key'},
            timeout=10,
        )

    def test_get_tmdb_episode_details_returns_none_on_error(self):
        """Returns None when fetching TMDB episode details fails."""
        self.mock_session.get.side_effect = requests.exceptions.RequestException("404")

        result = self.client.get_tmdb_episode_details(789)

        self.assertIsNone(result)
