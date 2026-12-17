from __future__ import annotations

from gamdl_credits_refresh.metadata import FREEFORM_PREFIX, build_tag_updates, clean_text


def _song():
    return {
        "id": "6805195215",
        "type": "songs",
        "attributes": {
            "name": "Track Name",
            "artistName": "Primary Artist",
            "albumName": "Album Name",
            "composerName": "Composer One / Composer Two",
            "genreNames": ["Pop", "Pop", "Dance"],
            "releaseDate": "2025-02-03",
            "trackNumber": 3,
            "discNumber": 1,
            "isrc": "USAAA2500001",
            "contentRating": "explicit",
            "isCompilation": False,
            "isGapless": True,
            "comments": "Catalog comment",
            "editorialNotes": {"short": "Short note", "standard": "Long note"},
            "movementName": "Movement I",
            "movementNumber": 1,
            "movementCount": 4,
            "workName": "Symphony",
            "workNumber": 7,
            "artistSortName": "Artist, Primary",
            "storefrontId": 143441,
        },
        "relationships": {
            "artists": {"data": [{"id": "123", "attributes": {"name": "Primary Artist"}}, {"id": "124", "attributes": {"name": "Guest Artist"}}]},
            "composers": {"data": [{"id": "555", "attributes": {"name": "Composer One"}}, {"id": "556", "attributes": {"name": "Composer Two"}}]},
            "genres": {"data": [{"id": "21", "attributes": {"name": "Pop"}}]},
            "albums": {"data": [{"id": "9988", "type": "albums", "attributes": {"name": "Album Name", "artistName": "Album Artist", "trackCount": 12, "discCount": 2, "recordLabel": "Example Records", "upc": "123456789012", "copyright": "℗ 2025 Example Records", "artistSortName": "Artist, Album"}}]},
            "credits": {"data": [
                {"relationships": {"credit-artists": {"data": [
                    {"attributes": {"name": "Producer One", "roleNames": ["Producer", "Executive Producer"]}},
                    {"attributes": {"name": "Mixer One / Mixer Two", "roleNames": ["Mix Engineer", "Mix Engineer"]}},
                    {"attributes": {"name": "AC/DC", "roleNames": ["Performer"]}},
                    {"attributes": {"name": "Producer One", "roleNames": ["Producer"]}},
                ]}}},
            ]},
        },
    }


def test_maps_standard_atoms_and_catalog_ids():
    tags = build_tag_updates(_song())
    assert tags["\xa9nam"] == "Track Name"
    assert tags["\xa9ART"] == "Primary Artist, Guest Artist"
    assert tags["\xa9alb"] == "Album Name"
    assert tags["aART"] == "Album Artist"
    assert tags["\xa9wrt"] == "Composer One, Composer Two"
    assert tags["\xa9gen"] == ["Pop", "Dance"]
    assert tags["\xa9day"] == "2025-02-03"
    assert tags["trkn"] == (3, 12)
    assert tags["disk"] == (1, 2)
    assert tags["cnID"] == 6805195215
    assert tags["atID"] == 123
    assert tags["cmID"] == 555
    assert tags["geID"] == 21
    assert tags["plID"] == 9988
    assert tags["rtng"] == 1
    assert tags["stik"] == 1
    assert tags["cpil"] is False
    assert tags["pgap"] is True
    assert tags["sfID"] == 143441
    assert tags["\xa9cmt"] == "Catalog comment"
    assert tags["\xa9mvi"] == 1
    assert tags["\xa9mvc"] == 4
    assert tags[FREEFORM_PREFIX + "Apple Music Work Number"] == "7"


def test_maps_all_credits_to_individual_itunes_freeform_atoms():
    tags = build_tag_updates(_song())
    assert tags[FREEFORM_PREFIX + "Producer"] == "Producer One"
    assert tags[FREEFORM_PREFIX + "Executive Producer"] == "Producer One"
    assert tags[FREEFORM_PREFIX + "Mix Engineer"] == "Mixer One, Mixer Two"
    assert tags[FREEFORM_PREFIX + "Performer"] == "AC/DC"
    assert tags[FREEFORM_PREFIX + "ISRC"] == "USAAA2500001"
    assert tags[FREEFORM_PREFIX + "UPC"] == "123456789012"
    assert tags[FREEFORM_PREFIX + "Label"] == "Example Records"
    assert not any("Credits JSON" in key for key in tags)


def test_sanitizes_unicode_whitespace_and_control_characters():
    assert clean_text("  Cafe\u0301\x00\n  Artist\tName  ") == "Café Artist Name"


def test_does_not_split_slashes_without_surrounding_spaces():
    tags = build_tag_updates(_song())
    assert tags[FREEFORM_PREFIX + "Performer"] == "AC/DC"


def test_unknown_primitive_metadata_is_preserved_as_freeform_not_raw_json():
    song = _song()
    song["attributes"]["audioTraits"] = ["dolby-atmos"]
    song["attributes"]["customAppleFlag"] = "Available"
    song["attributes"]["rawObject"] = {"secret": "not serialized"}
    tags = build_tag_updates(song)
    assert tags[FREEFORM_PREFIX + "Apple Music Custom Apple Flag"] == "Available"
    assert tags[FREEFORM_PREFIX + "Apple Music Audio Traits"] == "dolby-atmos"
    assert not any("Raw Object" in key for key in tags)


def test_sanitize_json_recursively_normalizes_strings_and_drops_unsafe_values():
    from gamdl_credits_refresh.metadata import sanitize_json

    cleaned = sanitize_json({
        "name": "  Cafe\u0301\x00 Song ",
        "roleNames": ["Producer", "Producer", "Mixer"],
        "nested": {"text": "  Line\n  One  "},
        "invalid": float("nan"),
    })
    assert cleaned == {
        "name": "Café Song",
        "roleNames": ["Producer", "Mixer"],
        "nested": {"text": "Line One"},
    }


def test_preserves_extra_primitive_catalog_attributes_as_named_freeforms():
    song = _song()
    song["attributes"]["isAppleDigitalMaster"] = True
    song["attributes"]["durationInMillis"] = 183000
    tags = build_tag_updates(song)
    assert tags[FREEFORM_PREFIX + "Apple Music Is Apple Digital Master"] == "true"
    assert tags[FREEFORM_PREFIX + "Apple Music Duration In Milliseconds"] == "183000"


def test_fallback_artist_and_composer_strings_use_comma_not_slash():
    song = _song()
    song["attributes"]["artistName"] = "Artist One / Artist Two"
    song["attributes"]["composerName"] = "Composer One / Composer Two"
    song["relationships"].pop("artists")
    song["relationships"].pop("composers")
    tags = build_tag_updates(song)
    assert tags["\xa9ART"] == "Artist One, Artist Two"
    assert tags["\xa9wrt"] == "Composer One, Composer Two"
