"""Parse DPMV's public news listing without external libraries."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

BASE = "https://dpmv.hu"
DATE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")


@dataclass(frozen=True)
class Notice:
    """One news item as shown in the listing."""

    title: str
    url: str
    published: str
    excerpt: str


@dataclass(frozen=True)
class Listing:
    """Usable notices and the number of news boxes that could not be read."""

    notices: list[Notice]
    invalid: int


def _is_notice_url(url: str) -> bool:
    """Accept only individual news pages on the provider's own host."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.netloc.lower() == "dpmv.hu"
        and parsed.path.startswith("/hirek/")
        and len(parsed.path) > len("/hirek/")
    )


class ListingParser(HTMLParser):
    """Collect news boxes. Only div nesting counts, so stray inline tags do no harm."""

    def __init__(self) -> None:
        """Start outside any news box."""
        super().__init__(convert_charrefs=True)
        self.notices: list[Notice] = []
        self.invalid = 0
        self._record: dict[str, str] | None = None
        self._is_news = False
        self._depth = 0
        self._capture: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Open a box or start reading one of its fields."""
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        if tag == "div" and "box" in classes:
            # A new box also ends a previous one whose closing tag is missing.
            self.finish_box()
            self._record, self._depth = {}, 1
            return
        if self._record is None:
            return
        if tag == "footer":
            self.finish_box()
        elif tag == "div":
            self._end_capture()
            self._depth += 1
        elif tag == "br":
            self._text.append(" ")
        elif tag == "a":
            try:
                url = urljoin(BASE, values.get("href") or "")
            except ValueError:
                # A malformed link must not prevent parsing the rest of the page.
                url = ""
            is_title = "title" in classes
            self._is_news = self._is_news or is_title or _is_notice_url(url)
            if is_title and "title" not in self._record:
                self._record["url"] = url
                self._start_capture("title")
        elif tag == "small" and "published" not in self._record:
            self._start_capture("published")
        elif tag == "p":
            self._end_capture()
            if "excerpt" not in self._record:
                self._start_capture("excerpt")

    def handle_data(self, data: str) -> None:
        """Keep text only while a field is being read."""
        if self._capture:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Finish the current field or box."""
        if self._record is None:
            return
        if (self._capture, tag) in {("title", "a"), ("published", "small"), ("excerpt", "p")}:
            self._end_capture()
        elif tag == "div":
            self._end_capture()
            self._depth -= 1
            if self._depth == 0:
                self.finish_box()

    def finish_box(self) -> None:
        """Store the box, or count it when a news item cannot be read."""
        self._end_capture()
        record, is_news = self._record, self._is_news
        self._record, self._is_news = None, False
        # Other page elements may share the class without being news.
        if record is None or not is_news:
            return
        published = record.get("published", "")
        try:
            if not DATE.fullmatch(published):
                raise ValueError("unexpected date format")
            datetime.strptime(published, "%Y-%m-%d %H:%M")
            if not record.get("title") or not _is_notice_url(record.get("url", "")):
                raise ValueError("missing title or link")
        except ValueError:
            self.invalid += 1
            return
        self.notices.append(
            Notice(record["title"], record["url"], published, record.get("excerpt", ""))
        )

    def _start_capture(self, field: str) -> None:
        self._end_capture()
        self._capture, self._text = field, []

    def _end_capture(self) -> None:
        if self._capture and self._record is not None:
            self._record[self._capture] = " ".join("".join(self._text).split())
        self._capture = None


def parse_listing(html: str) -> Listing:
    """Read a listing page. Fail when most of it cannot be understood."""
    parser = ListingParser()
    parser.feed(html)
    parser.close()
    parser.finish_box()
    if not parser.notices:
        raise ValueError("DPMV news listing structure not recognised")
    if parser.invalid > len(parser.notices):
        raise ValueError(
            f"{parser.invalid} of {parser.invalid + len(parser.notices)} DPMV notices unreadable"
        )
    return Listing(parser.notices, parser.invalid)


def normalize(text: str) -> str:
    """Ignore case, accents and repeated whitespace."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


# Common case endings after removing accents, for example Pécelen or Gyálról.
CASE = (
    r"(?:n|on|en|an|ban|ben|ba|be|bol|rol|tol|ra|re|hoz|hez|nal|nel|nak|nek|ert|ig"
    r"|t|ot|et|at)"
)
# Adjectives and residents, for example péceli, péceliek or pécelieknek.
ADJECTIVE = r"(?:i(?:ek|ak)?(?:nek|nak|et|at)?)"
# "Kerepesi út" is a street, often in another town.
STREET = (
    r"(?!\s+(?:ut(?:on|ra|i|ja|jan)?|u|utca\w*|ter(?:en|re|i)?|korut\w*|koz(?:ben|i)?"
    r"|setany\w*)\b)"
)
# The provider's own address must not count as a notice for Gyál.
OFFICE = re.compile(r"(?:\b\d{4}\s+)?\bgyal,?\s+korosi\s+ut\s+190\b")


def town_pattern(town: str) -> re.Pattern[str]:
    """Match a town name with its usual Hungarian endings."""
    name = normalize(town)
    # Szigethalom -> Szigethalmon, Halásztelek -> halásztelki.
    stems = {name}
    for ending, short in (("halom", "halm"), ("telek", "telk")):
        if name.endswith(ending):
            stems.add(name.removesuffix(ending) + short)
    # Délegyháza -> délegyházi.
    adjectives = stems | ({name[:-1]} if name.endswith(("a", "e")) else set())
    exact = re.escape(name)
    inflected = "|".join(map(re.escape, sorted(stems)))
    adjective = "|".join(map(re.escape, sorted(adjectives)))
    return re.compile(
        rf"(?<!\w)(?:{exact}|(?:{inflected}){CASE}|(?:{adjective}){ADJECTIVE})(?!\w){STREET}"
    )


def matches(notice: Notice, town: str) -> bool:
    """Tell whether the title or excerpt names the town. This is not household coverage."""
    text = OFFICE.sub(" ", normalize(f"{notice.title} | {notice.excerpt}"))
    return bool(town_pattern(town).search(text))
