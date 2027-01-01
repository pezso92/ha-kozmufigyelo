"""Parse DPMV's public news listing without external libraries."""
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
import re
import unicodedata
from urllib.parse import urljoin, urlparse

BASE = 'https://dpmv.hu'
DATE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$')

@dataclass(frozen=True)
class Notice:
    title: str
    url: str
    published: str
    excerpt: str

class ListingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.record = None
        self.capture = None
        self.text = []
        self.notices = []
        self.box_depth = None
        self.seen_boxes = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('br', 'img', 'meta', 'link', 'input', 'hr', 'source', 'wbr'):
            if self.capture and tag == 'br': self.text.append(' ')
            return
        self.stack.append(tag)
        classes = attrs.get('class', '').split()
        if tag == 'div' and 'box' in classes and self.record is None:
            self.record = {'title':'', 'url':'', 'published':'', 'excerpt':''}
            self.box_depth = len(self.stack)
            self.seen_boxes += 1
        elif self.record is not None:
            if tag == 'a' and 'title' in classes and not self.record['title']:
                self.record['url'] = urljoin(BASE, attrs.get('href', ''))
                self.capture, self.text = 'title', []
            elif tag == 'small' and not self.record['published']:
                self.capture, self.text = 'published', []
            elif tag == 'p' and not self.record['excerpt']:
                self.capture, self.text = 'excerpt', []

    def handle_data(self, data):
        if self.capture: self.text.append(data)

    def handle_endtag(self, tag):
        if self.record is None or not self.stack:
            if self.stack and self.stack[-1] == tag: self.stack.pop()
            return
        if self.capture and ((self.capture == 'title' and tag == 'a') or (self.capture == 'published' and tag == 'small') or (self.capture == 'excerpt' and tag == 'p')):
            self.record[self.capture] = ' '.join(''.join(self.text).split())
            self.capture = None
        if tag == 'div' and len(self.stack) == self.box_depth:
            r = self.record
            u = urlparse(r['url'])
            if r['title'] and DATE.fullmatch(r['published']) and u.scheme == 'https' and u.hostname == 'dpmv.hu' and u.path.startswith('/hirek/'):
                datetime.strptime(r['published'], '%Y-%m-%d %H:%M')
                self.notices.append(Notice(**r))
            self.record = None
            self.box_depth = None
        if self.stack and self.stack[-1] == tag: self.stack.pop()


def parse_listing(html):
    parser = ListingParser()
    parser.feed(html)
    if not parser.notices:
        raise ValueError('DPMV news listing structure not recognised')
    return parser.notices


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def matches(notice, town):
    # Match the configured town as a whole word; no inferred household coverage.
    return bool(re.search(r'(?<!\w)' + re.escape(normalize(town.strip())) + r'(?!\w)', normalize(notice.title + ' ' + notice.excerpt)))
