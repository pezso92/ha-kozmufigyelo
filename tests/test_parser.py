"""Tests for the DPMV listing parser and town matching."""

import pytest

from custom_components.kozmufigyelo.parser import Notice, _is_notice_url, matches, parse_listing

from .listing import ROWS, box, page


def notice(title, excerpt=""):
    """Build a notice with only the matched fields set."""
    return Notice(title, "https://dpmv.hu/hirek/test", "2026-12-09 11:00", excerpt)


def test_extracts_all_fields():
    listing = parse_listing(page())
    assert listing.invalid == 0
    assert [(n.title, n.published, n.excerpt) for n in listing.notices] == ROWS
    assert listing.notices[0].url == "https://dpmv.hu/hirek/hir-0"


def test_sidebar_and_footer_are_not_news():
    sidebar = (
        '<li><a href="https://dpmv.hu/hirek/regi">Pécel<small>2026-01-01 10:00</small></a></li>'
    )
    listing = parse_listing(page(extra=sidebar))
    assert len(listing.notices) == len(ROWS)
    # The last news item has no text. The footer must not fill the gap.
    assert listing.notices[-1].excerpt == ""


@pytest.mark.parametrize(
    "markup",
    ["<span>", "<p>", "<embed src='x'>", "</b>", "<br>", "<div>", "<ul><li>"],
)
def test_stray_markup_affects_nothing_else(markup):
    broken = box("Értesítő - Gyál", "2026-12-30 10:00", f"Szöveg{markup}", slug="gyal")
    listing = parse_listing(page(extra=broken))
    assert listing.invalid == 0
    assert [n.title for n in listing.notices] == ["Értesítő - Gyál", *(row[0] for row in ROWS)]


def test_missing_box_end_in_last_item_does_not_read_footer():
    html = page([("Felhívás", "2026-08-04 12:00", "")]).replace("</div></div></main>", "</main>")
    html = html.replace("<p></p>", "")
    assert parse_listing(html).notices[0].excerpt == ""


@pytest.mark.parametrize("published", ["2026.12.30 10:00", "2026-02-30 10:00", "tegnap", ""])
def test_unreadable_item_is_counted_and_others_remain(published):
    listing = parse_listing(page(extra=box("Értesítő - Gyál", published, "x")))
    assert listing.invalid == 1
    assert len(listing.notices) == len(ROWS)


def test_mostly_unreadable_page_is_an_error():
    rows = [(title, date.replace("-", "."), text) for title, date, text in ROWS]
    with pytest.raises(ValueError, match="7 of 8"):
        parse_listing(page([ROWS[0], *rows[1:]]))


def test_malformed_links_do_not_discard_the_listing():
    """Malformed URLs in either a title or an unrelated link stay local to the box."""
    broken = (
        '<div class="box"><a class="title" href="https://[broken">Értesítő - Gyál</a>'
        "<small>2026-12-30 10:00</small></div>"
    )
    unrelated = (
        '<div class="box"><a class="title" href="/hirek/valid">Értesítő - Pécel</a>'
        '<small>2026-12-30 11:00</small><a href="https://[broken">Más</a></div>'
    )
    listing = parse_listing(page(extra=broken + unrelated))
    assert listing.invalid == 1
    assert len(listing.notices) == len(ROWS) + 1
    assert listing.notices[0].url == "https://dpmv.hu/hirek/valid"


@pytest.mark.parametrize(
    "url",
    [
        r"https://evil.com\@dpmv.hu/hirek/a",
        "https://dpmv.hu:abc/hirek/a",
        "https://user@dpmv.hu/hirek/a",
        "https://dpmv.hu:443/hirek/a",
    ],
)
def test_notice_url_rejects_noncanonical_authority(url):
    assert not _is_notice_url(url)
    broken = (
        f'<div class="box"><a class="title" href="{url}">Értesítő - Gyál</a>'
        '<small>2026-12-30 10:00</small></div>'
    )
    listing = parse_listing(page(extra=broken))
    assert listing.invalid == 1
    assert len(listing.notices) == len(ROWS)


def test_notice_url_accepts_provider_host_case_insensitively():
    assert _is_notice_url("https://DPMV.HU/hirek/a")


@pytest.mark.parametrize(
    "html",
    [
        "<html>maintenance</html>",
        "",
        page().replace("https://dpmv.hu/hirek/", "https://example.com/hirek/"),
        page().replace('class="title"', 'class="headline"'),
    ],
)
def test_changed_structure_is_an_error(html):
    with pytest.raises(ValueError):
        parse_listing(html)


@pytest.mark.parametrize(
    ("town", "text"),
    [
        ("Pécel", "Értesítő - Pécel"),
        ("pecel", "ÉRTESÍTŐ - PÉCEL"),
        (" Pécel ", "Ivóvízhálózat tisztítás Pécelen"),
        ("Pécel", "Tisztelt Péceliek!"),
        ("Pécel", "a péceli területen"),
        ("Délegyháza", "Tisztelt délegyházi Felhasználók!"),
        ("Délegyháza", "munkák Délegyházán"),
        ("Dunavarsány", "Lakossági Tájékoztató-Dunavarsány"),
        ("Dunavarsány", "a dunavarsányi Felhasználókat"),
        ("Szigethalom", "Szigethalmon vízhiány várható"),
        ("Szigethalom", "a szigethalmi lakosok"),
        ("Szigethalom", "Szigethalomban"),
        ("Halásztelek", "halásztelki felhasználók"),
        ("Gyál", "Gyálon és Gyálról"),
        ("Gyál", "Gyál, Kőrösi út 12."),
        ("Üllő", "Üllőn"),
        ("Kerepes", "Kerepes, Sólyom utca"),
    ],
)
def test_matches_town_and_its_endings(town, text):
    assert matches(notice(text), town)
    assert matches(notice("Tájékoztatás", text), town)


@pytest.mark.parametrize(
    ("town", "text"),
    [
        ("Péc", "Értesítő - Pécel"),
        ("Halom", "Szigethalom"),
        ("Kerepes", "Kistarcsa, Kerepesi út 12."),
        ("Üllő", "Budapest, Üllői út"),
        ("Gyál", "Ügyfélszolgálat: 2360 Gyál, Kőrösi út 190."),
        ("Pécel", "Felhívás - Vízkorlátozás"),
        ("Pécel", "Értesítő - Kistarcsa"),
    ],
)
def test_does_not_match_other_places(town, text):
    assert not matches(notice(text), town)


def test_notice_does_not_claim_an_outage():
    assert not hasattr(parse_listing(page()).notices[0], "is_outage")
