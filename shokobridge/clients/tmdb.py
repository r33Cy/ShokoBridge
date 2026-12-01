# shokobridge/clients/tmdb.py
import logging
import json
import os
import re
import time
import requests

class TMDbClient:
    """A client for interacting with The Movie Database (TMDb) API."""

    def __init__(self, api_key, cache_path, session):
        """
        Initializes the TMDbClient.

        :param api_key: The TMDb API key.
        :param cache_path: The file path for the TMDb cache.
        :param session: A requests.Session object for making HTTP requests.
        """
        self.api_key = api_key
        self.cache_path = cache_path
        self.session = session
        self.cache = self._load_cache()
        logging.debug("TMDbClient initialized.")

    def _load_cache(self):
        """Loads the TMDb cache from a JSON file."""
        if os.path.exists(self.cache_path):
            logging.debug("Loading TMDb cache from %s", self.cache_path)
            try:
                with open(self.cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logging.error("Failed to load TMDb cache: %s. Starting with an empty cache.", e)
                return {}
        return {}

    def save_cache(self):
        """Saves the TMDb cache to a JSON file."""
        logging.debug("Saving TMDb cache to %s", self.cache_path)
        try:
            with open(self.cache_path, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=4)
        except IOError as e:
            logging.error("Failed to save TMDb cache: %s", e)

    def _get_cached(self, cache_key, endpoint, log_label, extract=None, default=None):
        """Fetches a TMDb endpoint with JSON caching and redacted error logging."""
        if cache_key in self.cache:
            logging.debug("    > TMDb %s found in cache.", log_label)
            return self.cache[cache_key]

        logging.info("    > Querying TMDb API for %s...", log_label)
        params = {'api_key': self.api_key}
        try:
            time.sleep(0.25)
            response = self.session.get(f"https://api.themoviedb.org/3/{endpoint}", params=params, timeout=10)
            response.raise_for_status()
            payload = response.json()
            data = extract(payload) if extract else payload
            logging.debug("    > TMDb %s fetched and cached.", log_label)
            self.cache[cache_key] = data
            return data
        except requests.exceptions.RequestException as e:
            safe_err = re.sub(r'([?&]api_key=)[^&\s]+', r'\1REDACTED', str(e))
            logging.error("    > FAILED to get TMDb %s. Error: %s", log_label, safe_err)
            return default

    def get_series_details(self, tmdb_id):
        """Fetches series details from TMDb, using the cache."""
        return self._get_cached(f"series_{tmdb_id}", f"tv/{tmdb_id}", f"Series ID {tmdb_id}")

    def get_movie_details(self, tmdb_id):
        """Fetches movie details from TMDb, using the cache."""
        return self._get_cached(f"movie_{tmdb_id}", f"movie/{tmdb_id}", f"Movie ID {tmdb_id}")

    def get_season_details(self, tmdb_id, season_number):
        """Fetches season details for a series from TMDb, using the cache."""
        return self._get_cached(
            f"season_{tmdb_id}_{season_number}",
            f"tv/{tmdb_id}/season/{season_number}",
            f"Season {season_number} for Series {tmdb_id}",
            extract=lambda payload: payload.get('episodes', []),
            default=[],
        )