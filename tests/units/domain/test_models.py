from medicure.domain.models import DubbingSupplier, MovieInfo


def test_dubbing_supplier_to_list_and_to_dict() -> None:
    """Serialize DubbingSupplier minimally as positional list or dict."""
    minimal = DubbingSupplier("original", 0, "eng")
    assert minimal.to_list() == ["original", 0, "eng"]
    assert minimal.to_dict() == {
        "name": "original",
        "file_id": 0,
        "correct_language_code": "eng",
    }

    with_gap = DubbingSupplier(
        name="TinyMoviez",
        file_id=1,
        correct_language_code="per",
        audio_search_pattern=r"TinyMoviez\.co",
    )
    assert with_gap.to_list() == [
        "TinyMoviez",
        1,
        "per",
        None,
        None,
        r"TinyMoviez\.co",
    ]
    assert with_gap.to_dict() == {
        "name": "TinyMoviez",
        "file_id": 1,
        "correct_language_code": "per",
        "audio_search_pattern": r"TinyMoviez\.co",
    }


def test_movie_info_formatted_name() -> None:
    """Format canonical movie title and release year."""
    info = MovieInfo(title="The Batman", release_year="2022")
    assert info.formatted_name == "The Batman - 2022"
