"""The name a location is kept under: made of letters, digits and `-`
alone, so a name written by a model reaches no other file."""

import pytest

from nevrland.backend.app.gallery import location_slug


class TestLocationSlug:
    @pytest.mark.parametrize(
        ("name", "slug"),
        [
            ("The Hall", "the-hall"),
            ("THE HALL", "the-hall"),
            ("Straße 12", "strasse-12"),
            ("  The Keeper's   Hall! ", "the-keeper-s-hall"),
            ("old_mill -- (east)", "old-mill-east"),
            ("Старая Мельница", "старая-мельница"),
            ("東の 塔", "東の-塔"),
            ("../../etc/passwd", "etc-passwd"),
            ("a\\b\0c", "a-b-c"),
        ],
    )
    def test_letters_and_digits_are_kept_and_each_other_run_is_one_dash(
        self, name: str, slug: str
    ) -> None:
        assert location_slug(name) == slug

    @pytest.mark.parametrize("name", ["", "   ", "../..", "!?-_"])
    def test_a_name_with_nothing_to_keep_gives_nothing(self, name: str) -> None:
        assert location_slug(name) == ""

    def test_a_long_name_is_cut_at_sixty(self) -> None:
        assert location_slug("a" * 200) == "a" * 60

    def test_a_cut_leaves_no_dash_at_the_end(self) -> None:
        assert location_slug("a" * 59 + " tower") == "a" * 59

    def test_a_slug_is_its_own_slug(self) -> None:
        for name in ("The Hall", "İstanbul", "a" * 59 + " tower"):
            assert location_slug(location_slug(name)) == location_slug(name)
