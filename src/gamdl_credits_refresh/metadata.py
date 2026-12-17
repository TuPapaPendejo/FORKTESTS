"""Sanitize Apple Music JSON and map it to standard MP4/iTunes atoms."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterable
from typing import Any


# Apple/iTunes/QuickTime native MP4 atom keys accepted by Mutagen's MP4 writer.
STANDARD_TEXT_ATOMS = {
    "title": "\xa9nam",
    "artist": "\xa9ART",
    "album": "\xa9alb",
    "album_artist": "aART",
    "composer": "\xa9wrt",
    "genre": "\xa9gen",
    "release_date": "\xa9day",
    "copyright": "cprt",
    "comment": "\xa9cmt",
    "description": "desc",
    "long_description": "ldes",
    "title_sort": "sonm",
    "artist_sort": "soar",
    "album_sort": "soal",
    "album_artist_sort": "soaa",
    "composer_sort": "soco",
    "work": "\xa9wrk",
    "movement_name": "\xa9mvn",
    "xid": "xid ",
}
FREEFORM_PREFIX = "----:com.apple.iTunes:"

# These fields are written elsewhere as dedicated atoms or deliberately not
# copied (binary, volatile, private, or media-resource payloads).
MAPPED_ATTRIBUTE_NAMES = {
    "name", "artistName", "albumName", "composerName", "genreNames",
    "releaseDate", "trackNumber", "discNumber", "contentRating",
    "isCompilation", "isGapless", "gapless", "isrc", "copyright", "comments", "comment",
    "recordLabel", "upc", "trackCount", "discCount", "artistId",
    "albumId", "composerId", "genreId", "editorialNotes",
    "movementName", "movementNumber", "movementCount", "workName", "xid",
    "sortName", "artistSortName", "albumSortName", "composerSortName", "storefrontId",
}
SKIP_ATTRIBUTE_NAMES = {
    "artwork", "previews", "playParams", "url", "offers",
    "editorialVideo", "extendedAssetUrls", "contentRating", "isCompilation",
}


def clean_text(value: Any) -> str | None:
    """Normalize text to NFC, strip controls and collapse unsafe whitespace."""
    if not isinstance(value, str):
        return None
    value = unicodedata.normalize("NFC", value)
    chars: list[str] = []
    for char in value:
        category = unicodedata.category(char)
        if category == "Cc" and char not in "\t\r\n":
            continue
        if category == "Cf" and char not in {"\u200d", "\u200c"}:
            continue
        chars.append(char)
    normalized = " ".join("".join(chars).split())
    return normalized or None


def sanitize_json(value: Any) -> Any:
    """Recursively sanitize Apple JSON without flattening nested relations.

    Text is normalized to Unicode NFC and stripped of unsafe control and
    formatting characters. Arrays retain order; duplicate primitive values
    are removed. Non-finite numbers and unsupported Python objects are
    discarded. The function never serializes the response into an MP4 atom.
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, list):
        result: list[Any] = []
        seen: set[tuple[type, Any]] = set()
        for item in value:
            cleaned = sanitize_json(item)
            if cleaned is None:
                continue
            if isinstance(cleaned, (str, int, float, bool)):
                marker = (type(cleaned), cleaned)
                if marker in seen:
                    continue
                seen.add(marker)
            result.append(cleaned)
        return result
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            if not isinstance(raw_key, str):
                continue
            key = unicodedata.normalize("NFC", raw_key).strip()
            if not key or any(unicodedata.category(ch) == "Cc" for ch in key):
                continue
            cleaned = sanitize_json(raw_value)
            if cleaned is not None:
                result[key] = cleaned
        return result
    return None


def _dedupe(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = clean_text(value)
        if not text:
            continue
        key = text.casefold()
        if key not in seen:
            seen.add(key)
            result.append(text)
    return result


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return _dedupe([value])
    if isinstance(value, (list, tuple)):
        return _dedupe(item for item in value if isinstance(item, str))
    return []


def _resource_names(relationship: Any, *, split_contributors: bool = False) -> list[str]:
    if not isinstance(relationship, dict):
        return []
    data = relationship.get("data")
    if not isinstance(data, list):
        return []
    names: list[str] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        attrs = item.get("attributes")
        if isinstance(attrs, dict):
            name = attrs.get("name") or attrs.get("title")
            if isinstance(name, str):
                names.extend(_split_contributors(name) if split_contributors else [name])
    return _dedupe(names)


def _split_contributors(value: str) -> list[str]:
    """Split explicit slash-delimited contributors without splitting AC/DC."""
    # A slash is a delimiter only when surrounded by whitespace. Preserve
    # artist names and group names such as AC/DC and Guns N' Roses.
    return _dedupe(re.split(r"\s+\/\s+", value))


def _as_positive_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isascii() and value.strip().isdecimal():
        number = int(value.strip())
        return number if number > 0 else None
    return None


def _editorial_text(value: Any, key: str) -> str | None:
    if not isinstance(value, dict):
        return None
    return clean_text(value.get(key))


def _credit_values(relationships: dict[str, Any]) -> dict[str, list[str]]:
    """Parse View Credits categories into exact Apple role-name labels."""
    credits = relationships.get("credits")
    data = credits.get("data") if isinstance(credits, dict) else None
    if not isinstance(data, list):
        return {}

    roles: dict[str, list[str]] = {}
    role_keys: dict[str, str] = {}
    for category in data:
        if not isinstance(category, dict):
            continue
        category_relationships = category.get("relationships")
        if not isinstance(category_relationships, dict):
            continue
        contributors = (
            category_relationships.get("credit-artists")
            or category_relationships.get("creditArtists")
        )
        contributor_data = contributors.get("data") if isinstance(contributors, dict) else None
        if not isinstance(contributor_data, list):
            continue
        for contributor in contributor_data:
            if not isinstance(contributor, dict):
                continue
            attrs = contributor.get("attributes")
            if not isinstance(attrs, dict):
                continue
            name = clean_text(attrs.get("name"))
            role_names = attrs.get("roleNames")
            if not name or not isinstance(role_names, list):
                continue
            names = _split_contributors(name)
            for role_value in role_names:
                role = clean_text(role_value)
                if not role:
                    continue
                normalized_role = role.casefold()
                key = role_keys.setdefault(normalized_role, role)
                roles.setdefault(key, [])
                roles[key] = _dedupe([*roles[key], *names])
    return roles


def _freeform_key(label: str) -> str:
    # Apple roleNames normally are short labels. Remove CR/LF and colon so a
    # payload cannot create malformed or surprising atom identifiers.
    safe = clean_text(label) or "Unknown"
    safe = safe.replace(":", " - ")
    return FREEFORM_PREFIX + safe


def _add_freeform(target: dict[str, Any], label: str, value: Any) -> None:
    values = _string_list(value)
    if not values:
        return
    key = _freeform_key(label)
    merged = _dedupe([*(target.get(key, []) if isinstance(target.get(key), list) else ([target[key]] if isinstance(target.get(key), str) else [])), *values])
    target[key] = ", ".join(merged)


def _map_simple_attributes(
    target: dict[str, Any], attributes: dict[str, Any], *, prefix: str
) -> None:
    """Preserve remaining scalar Apple fields as named iTunes freeform atoms."""
    for raw_key, raw_value in attributes.items():
        if raw_key in MAPPED_ATTRIBUTE_NAMES or raw_key in SKIP_ATTRIBUTE_NAMES:
            continue
        key = clean_text(raw_key)
        if not key or key.startswith("_"):
            continue
        values: list[str] = []
        if isinstance(raw_value, str):
            cleaned = clean_text(raw_value)
            if cleaned:
                values = [cleaned]
        elif isinstance(raw_value, bool):
            values = [str(raw_value).lower()]
        elif isinstance(raw_value, (int, float)):
            values = [str(raw_value)]
        elif isinstance(raw_value, list) and all(isinstance(v, (str, int, float, bool)) for v in raw_value):
            values = _dedupe(str(v).lower() if isinstance(v, bool) else str(v) for v in raw_value)
        if values:
            human_key = re.sub(r"(?<!^)(?=[A-Z])", " ", key).replace("_", " ").strip()
            human_key = human_key.replace("Millis", "Milliseconds")
            human_key = human_key[:1].upper() + human_key[1:]
            _add_freeform(target, f"{prefix}{human_key}", values)


def build_tag_updates(song: dict[str, Any], album: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build sanitized MP4 atom updates from one Apple catalog song resource."""
    song = sanitize_json(song)
    album = sanitize_json(album) if album is not None else None
    if not isinstance(song, dict) or not isinstance(song.get("attributes"), dict):
        raise ValueError("Song catalog resource has no attributes object")
    attrs: dict[str, Any] = song["attributes"]
    relationships = song.get("relationships") if isinstance(song.get("relationships"), dict) else {}
    album_resource: dict[str, Any] | None = None
    album_relationship = relationships.get("albums")
    if isinstance(album_relationship, dict):
        album_data = album_relationship.get("data")
        if isinstance(album_data, list) and album_data and isinstance(album_data[0], dict):
            album_resource = album_data[0]
    if album is not None:
        album_resource = album
    album_attrs = album_resource.get("attributes", {}) if isinstance(album_resource, dict) else {}
    if not isinstance(album_attrs, dict):
        album_attrs = {}

    tags: dict[str, Any] = {}

    def add_text(atom: str, value: Any) -> None:
        text = clean_text(value)
        if text:
            tags[atom] = text

    add_text("\xa9nam", attrs.get("name"))
    artist_names = _resource_names(relationships.get("artists"), split_contributors=True)
    artist_fallback = _split_contributors(attrs.get("artistName")) if isinstance(attrs.get("artistName"), str) else []
    add_text("\xa9ART", ", ".join(artist_names or artist_fallback))
    add_text("\xa9alb", attrs.get("albumName") or album_attrs.get("name"))
    album_artist_value = album_attrs.get("artistName") or attrs.get("albumArtistName")
    album_artist_names = _split_contributors(album_artist_value) if isinstance(album_artist_value, str) else []
    add_text("aART", ", ".join(album_artist_names))

    composer_names = _resource_names(relationships.get("composers"), split_contributors=True)
    composer_fallback = _split_contributors(attrs.get("composerName")) if isinstance(attrs.get("composerName"), str) else []
    add_text("\xa9wrt", ", ".join(composer_names or composer_fallback))
    genre_names = _string_list(attrs.get("genreNames")) or _resource_names(relationships.get("genres"))
    if genre_names:
        tags["\xa9gen"] = genre_names

    add_text("\xa9day", attrs.get("releaseDate") or album_attrs.get("releaseDate"))
    add_text("cprt", album_attrs.get("copyright") or attrs.get("copyright"))
    add_text("\xa9cmt", attrs.get("comments") or attrs.get("comment"))
    add_text("desc", _editorial_text(attrs.get("editorialNotes"), "short"))
    add_text("ldes", _editorial_text(attrs.get("editorialNotes"), "standard"))
    add_text("sonm", attrs.get("sortName"))
    add_text("soar", attrs.get("artistSortName"))
    add_text("soal", attrs.get("albumSortName"))
    add_text("soaa", album_attrs.get("artistSortName"))
    add_text("soco", attrs.get("composerSortName"))
    add_text("\xa9wrk", attrs.get("workName"))
    add_text("\xa9mvn", attrs.get("movementName"))
    add_text("xid ", attrs.get("xid"))

    track = _as_positive_int(attrs.get("trackNumber"))
    track_total = _as_positive_int(album_attrs.get("trackCount") or attrs.get("trackCount"))
    if track is not None:
        tags["trkn"] = (track, track_total or 0)
    disc = _as_positive_int(attrs.get("discNumber"))
    disc_total = _as_positive_int(album_attrs.get("discCount") or attrs.get("discCount"))
    if disc is not None:
        tags["disk"] = (disc, disc_total or 0)

    catalog_id = _as_positive_int(song.get("id"))
    if catalog_id is not None:
        tags["cnID"] = catalog_id
    for relationship_name, atom, attribute_name in (
        ("artists", "atID", "artistId"),
        ("composers", "cmID", "composerId"),
        ("genres", "geID", "genreId"),
    ):
        rel = relationships.get(relationship_name)
        data = rel.get("data") if isinstance(rel, dict) else None
        identifier = None
        if isinstance(data, list) and data and isinstance(data[0], dict):
            identifier = _as_positive_int(data[0].get("id"))
        identifier = identifier or _as_positive_int(attrs.get(attribute_name))
        if identifier is not None:
            tags[atom] = identifier
    album_id = _as_positive_int(album_resource.get("id")) if album_resource else None
    album_id = album_id or _as_positive_int(attrs.get("albumId"))
    if album_id is not None:
        tags["plID"] = album_id
    storefront_id = _as_positive_int(attrs.get("storefrontId"))
    if storefront_id is not None:
        tags["sfID"] = storefront_id

    isrc = clean_text(attrs.get("isrc"))
    if isrc:
        _add_freeform(tags, "ISRC", isrc)
    upc = clean_text(album_attrs.get("upc") or attrs.get("upc"))
    if upc:
        _add_freeform(tags, "UPC", upc)
    label = clean_text(album_attrs.get("recordLabel") or attrs.get("recordLabel"))
    if label:
        _add_freeform(tags, "Label", label)

    content_rating = clean_text(attrs.get("contentRating"))
    if content_rating and content_rating.casefold() in {"explicit", "clean"}:
        tags["rtng"] = 1 if content_rating.casefold() == "explicit" else 2
    tags["stik"] = 1  # Music, not a movie or music video.
    compilation = attrs.get("isCompilation")
    if isinstance(compilation, bool):
        tags["cpil"] = compilation
    gapless = attrs.get("isGapless")
    if not isinstance(gapless, bool):
        gapless = attrs.get("gapless")
    if isinstance(gapless, bool):
        tags["pgap"] = gapless

    movement_number = _as_positive_int(attrs.get("movementNumber"))
    movement_count = _as_positive_int(attrs.get("movementCount"))
    if movement_number is not None:
        tags["\xa9mvi"] = movement_number
    if movement_count is not None:
        tags["\xa9mvc"] = movement_count

    for role, names in _credit_values(relationships).items():
        _add_freeform(tags, role, names)

    # Preserve additional primitive Apple attributes without dumping raw JSON,
    # URLs, artwork, lyrics, or opaque nested payloads into an atom.
    _map_simple_attributes(tags, attrs, prefix="Apple Music ")
    _map_simple_attributes(tags, album_attrs, prefix="Apple Music Album ")

    return tags
