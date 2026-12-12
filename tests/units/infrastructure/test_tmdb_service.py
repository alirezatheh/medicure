import httpx
import pytest

from medicure.domain.exceptions import TmdbError
from medicure.infrastructure.tmdb_service import HttpxTmdbService

_SAMPLE_TMDB = "sample-tmdb-value"


def test_tmdb_find_movie_tv_empty_and_get_season() -> None:
    """Resolve movies, TV shows, empty results, and TV seasons via httpx."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/3/find/tt1877830":
            return httpx.Response(
                200,
                json={
                    "movie_results": [
                        {"title": "The: Batman/Returns", "release_date": "2022-03-01"}
                    ],
                    "tv_results": [],
                },
            )
        if request.url.path == "/3/find/tt2442560":
            return httpx.Response(
                200,
                json={
                    "movie_results": [],
                    "tv_results": [{"id": 60574, "name": "Peaky: Blinders"}],
                },
            )
        if request.url.path == "/3/find/tt0000000":
            return httpx.Response(200, json={"movie_results": [], "tv_results": []})
        if request.url.path == "/3/tv/60574/season/6":
            return httpx.Response(
                200,
                json={
                    "name": "Series: 6",
                    "episodes": [
                        {"episode_number": 1, "name": "Black/Day"},
                    ],
                },
            )
        return httpx.Response(404)

    service = HttpxTmdbService(transport=httpx.MockTransport(handler))
    movie_lookup = service.find_by_imdb_id(imdb_id="tt1877830", api_key=_SAMPLE_TMDB)
    assert movie_lookup.movie is not None
    assert movie_lookup.movie.formatted_name == "The  Batman Returns - 2022"

    tv_lookup = service.find_by_imdb_id(imdb_id="tt2442560", api_key=_SAMPLE_TMDB)
    assert tv_lookup.tv_id == 60574
    assert tv_lookup.tv_name == "Peaky  Blinders"

    empty_lookup = service.find_by_imdb_id(imdb_id="tt0000000", api_key=_SAMPLE_TMDB)
    assert empty_lookup.movie is None
    assert empty_lookup.tv_id is None

    season = service.get_season(
        tv_id=60574,
        tv_name="Peaky Blinders",
        season_number=6,
        api_key=_SAMPLE_TMDB,
    )
    assert season.season_name == "Series  6"
    assert season.episodes[0].name == "Black Day"


def test_tmdb_error_paths_http_invalid_json_and_non_dict() -> None:
    """Raise TmdbError on HTTP errors, bad JSON, or non-object payloads."""
    http_err_svc = HttpxTmdbService(
        transport=httpx.MockTransport(lambda req: httpx.Response(500))
    )
    with pytest.raises(TmdbError, match="request failed"):
        http_err_svc.find_by_imdb_id(imdb_id="tt1", api_key=_SAMPLE_TMDB)

    bad_json_svc = HttpxTmdbService(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, content=b"{invalid")
        )
    )
    with pytest.raises(TmdbError, match="invalid JSON"):
        bad_json_svc.find_by_imdb_id(imdb_id="tt1", api_key=_SAMPLE_TMDB)

    list_svc = HttpxTmdbService(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json=["not-a-dict"])
        )
    )
    with pytest.raises(TmdbError, match="unexpected payload"):
        list_svc.find_by_imdb_id(imdb_id="tt1", api_key=_SAMPLE_TMDB)
