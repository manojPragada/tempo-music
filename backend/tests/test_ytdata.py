"""YouTube Data API v3 provider: search mapping + duration merge (respx, no net)."""

from __future__ import annotations

import os

import httpx
import respx

from app.config import get_settings
from app.providers.ytdata import YtDataProvider, _clean_title, _iso8601_to_ms


def test_iso8601_to_ms() -> None:
    assert _iso8601_to_ms("PT3M33S") == 213_000
    assert _iso8601_to_ms("PT1H2M3S") == 3_723_000
    assert _iso8601_to_ms("PT0S") is None
    assert _iso8601_to_ms(None) is None
    assert _iso8601_to_ms("garbage") is None


def test_clean_title() -> None:
    assert _clean_title("Blinding Lights (Official Video)") == "Blinding Lights"
    assert _clean_title("Dreams [Official Audio]") == "Dreams"
    assert _clean_title("Song (feat. X)") == "Song (feat. X)"  # not a filler tag


@respx.mock
def test_search_maps_videos_with_durations() -> None:
    os.environ["YTDATA_API_KEY"] = "test-key"
    get_settings.cache_clear()

    respx.get("https://www.googleapis.com/youtube/v3/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": {"videoId": "vid1"},
                        "snippet": {
                            "title": "Blinding Lights (Official Video)",
                            "channelTitle": "The Weeknd",
                            "channelId": "chan1",
                            "thumbnails": {
                                "default": {"url": "d.jpg", "width": 120},
                                "high": {"url": "h.jpg", "width": 480},
                            },
                        },
                    }
                ]
            },
        )
    )
    respx.get("https://www.googleapis.com/youtube/v3/videos").mock(
        return_value=httpx.Response(
            200,
            json={"items": [{"id": "vid1", "contentDetails": {"duration": "PT3M20S"}}]},
        )
    )

    import anyio

    provider = YtDataProvider()
    items = anyio.run(lambda: provider.search("blinding lights", filter="songs", limit=5))

    assert len(items) == 1
    it = items[0]
    assert it.type == "song"
    assert it.title == "Blinding Lights"  # suffix stripped
    assert it.video_id == "vid1"
    assert it.artists[0]["name"] == "The Weeknd"
    assert it.thumbnail == "h.jpg"  # widest
    assert it.duration_ms == 200_000

    os.environ.pop("YTDATA_API_KEY", None)
    get_settings.cache_clear()


def test_albums_filter_returns_empty() -> None:
    os.environ["YTDATA_API_KEY"] = "test-key"
    get_settings.cache_clear()
    import anyio

    provider = YtDataProvider()
    assert anyio.run(lambda: provider.search("x", filter="albums")) == []

    os.environ.pop("YTDATA_API_KEY", None)
    get_settings.cache_clear()
