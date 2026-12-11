from typing import Any

import httpx

from medicure.domain.exceptions import TmdbError
from medicure.domain.models import EpisodeInfo, MediaLookupResult, MovieInfo, SeasonInfo
from medicure.domain.services import MediaDomainService

DEFAULT_TMDB_BASE_URL = "https://api.themoviedb.org/3"


class HttpxTmdbService:
    """TMDB v3 REST API adapter backed by ``httpx``."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_TMDB_BASE_URL,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    def _get_json(
        self,
        path: str,
        *,
        params: dict[str, str],
    ) -> dict[str, Any]:
        """Issue an HTTP GET request to TMDB and decode a JSON object."""
        url = f"{self._base_url}{path}"
        try:
            with httpx.Client(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPError as exc:
            raise TmdbError(f"TMDB API request failed for {path}: {exc}") from exc
        except ValueError as exc:
            raise TmdbError(
                f"TMDB API returned invalid JSON for {path}: {exc}"
            ) from exc

        if not isinstance(payload, dict):
            raise TmdbError(f"TMDB API returned unexpected payload for {path}.")
        return payload

    def find_by_imdb_id(
        self,
        *,
        imdb_id: str,
        api_key: str,
    ) -> MediaLookupResult:
        """Look up a movie or TV show by IMDb identifier on TMDB."""
        payload = self._get_json(
            f"/find/{imdb_id}",
            params={"api_key": api_key, "external_source": "imdb_id"},
        )
        movie_results = payload.get("movie_results") or []
        if movie_results:
            movie = movie_results[0]
            title = MediaDomainService.escape_path_segment(str(movie["title"]))
            release_year = str(movie.get("release_date", ""))[:4]
            return MediaLookupResult(
                movie=MovieInfo(title=title, release_year=release_year)
            )

        tv_results = payload.get("tv_results") or []
        if tv_results:
            tv = tv_results[0]
            return MediaLookupResult(
                tv_id=int(tv["id"]),
                tv_name=MediaDomainService.escape_path_segment(str(tv["name"])),
            )

        return MediaLookupResult()

    def get_season(
        self,
        *,
        tv_id: int,
        tv_name: str,
        season_number: int,
        api_key: str,
    ) -> SeasonInfo:
        """Fetch canonical season name and episodes for a TV show."""
        payload = self._get_json(
            f"/tv/{tv_id}/season/{season_number}",
            params={"api_key": api_key},
        )
        season_name = MediaDomainService.escape_path_segment(str(payload["name"]))
        episodes = tuple(
            EpisodeInfo(
                episode_number=int(episode["episode_number"]),
                name=MediaDomainService.escape_path_segment(str(episode["name"])),
            )
            for episode in payload.get("episodes") or []
        )
        return SeasonInfo(
            show_name=tv_name,
            season_number=season_number,
            season_name=season_name,
            episodes=episodes,
        )
