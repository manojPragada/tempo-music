"""Phase 5 enrichment: title cleaning, match scoring, provider parsing, apply."""

from __future__ import annotations

import httpx
import respx
from fastapi.testclient import TestClient

from app.providers.listenbrainz import ListenBrainzProvider, TagHit
from app.providers.musicbrainz import MbCandidate, MusicBrainzProvider
from app.services.enrichment import (
    apply_track_enrichment,
    clean_title,
    match_recording,
    score_match,
)

_MB_JSON = {
    "recordings": [
        {
            "id": "rec-1",
            "title": "Midnight City",
            "length": 240000,
            "score": 100,
            "artist-credit": [
                {"name": "M83", "joinphrase": "", "artist": {"id": "art-1", "name": "M83"}}
            ],
            "releases": [{"id": "rel-1", "release-group": {"id": "rg-1"}}],
        }
    ]
}

_LB_JSON = {
    "rec-1": {
        "tag": {
            "recording": [
                {"tag": "indie", "count": 7, "genre_mbid": "g-1"},
                {"tag": "dream pop", "count": 4},
            ]
        }
    }
}


def test_clean_title_strips_noise() -> None:
    assert clean_title("Midnight City (Official Video)") == "Midnight City"
    assert clean_title("Song [Official Audio] (Lyrics)") == "Song"
    assert clean_title("Artist - Topic") == "Artist"
    assert clean_title("Plain Title") == "Plain Title"


def test_score_match_links_close_and_rejects_far() -> None:
    good = MbCandidate(
        recording_mbid="x", title="Midnight City", artist_credit="M83", length_ms=240000
    )
    bad = MbCandidate(
        recording_mbid="y", title="Totally Different", artist_credit="Someone", length_ms=90000
    )
    assert score_match("Midnight City", "M83", 240000, good) >= 0.82
    assert score_match("Midnight City", "M83", 240000, bad) < 0.82


@respx.mock
async def test_match_recording_parses_musicbrainz(client: TestClient) -> None:
    respx.get("https://musicbrainz.org/ws/2/recording").mock(
        return_value=httpx.Response(200, json=_MB_JSON)
    )
    mb = MusicBrainzProvider()
    result = await match_recording(mb, "Midnight City (Official Video)", "M83", 240000)
    await mb.aclose()
    assert result is not None
    cand, score = result
    assert cand.recording_mbid == "rec-1"
    assert cand.release_group_mbid == "rg-1"
    assert score >= 0.82


@respx.mock
async def test_listenbrainz_tags_parse(client: TestClient) -> None:
    respx.get("https://api.listenbrainz.org/1/metadata/recording/").mock(
        return_value=httpx.Response(200, json=_LB_JSON)
    )
    lb = ListenBrainzProvider()
    tags = await lb.recording_tags(["rec-1"])
    await lb.aclose()
    assert tags["rec-1"][0].tag == "indie"
    assert tags["rec-1"][0].genre_mbid == "g-1"


def test_apply_enrichment_writes_canonical_name_tags_and_art(client: TestClient) -> None:
    from sqlalchemy import select

    from app.db.engine import session_scope
    from app.db.models import Album, EntityTag, SearchDoc, Track

    with session_scope() as db:
        track = Track(title="midnight city (official video)", text_source="youtube")
        db.add(track)
        db.flush()
        track_id = track.id
        db.add(
            SearchDoc(
                entity_type="track", entity_id=track_id, title="midnight city (official video)"
            )
        )

    cand = MbCandidate(
        recording_mbid="rec-1",
        title="Midnight City",
        artist_credit="M83",
        length_ms=240000,
        release_group_mbid="rg-1",
        release_mbid="rel-1",
    )
    tags = [TagHit("indie", 7, "g-1"), TagHit("dream pop", 4)]

    with session_scope() as db:
        apply_track_enrichment(db, track_id, (cand, 0.95), tags)

    with session_scope() as db:
        track = db.get(Track, track_id)
        assert track is not None
        assert track.recording_mbid == "rec-1"
        assert track.title == "Midnight City"
        assert track.text_source == "musicbrainz"
        assert track.enriched_at is not None
        assert track.album_id is not None

        album = db.get(Album, track.album_id)
        assert album is not None and album.artwork_url is not None
        assert "rg-1" in album.artwork_url

        et = db.scalars(
            select(EntityTag).where(EntityTag.entity_id == track_id)
        ).all()
        assert {t.tag for t in et} == {"indie", "dream pop"}
        assert all(t.source == "listenbrainz" for t in et)

        doc = db.scalar(select(SearchDoc).where(SearchDoc.entity_id == track_id))
        assert doc is not None and doc.title == "Midnight City"
        assert "indie" in (doc.tags or "")
