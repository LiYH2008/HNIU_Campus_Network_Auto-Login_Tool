"""Read the public latest stable release without GitHub API credentials."""
from html.parser import HTMLParser
import re
from urllib.request import Request, urlopen

VERSION = "2.0.5"
RELEASES = "https://github.com/LiYH2008/HNIU_Campus_Network_Auto-Login_Tool/releases/"
LATEST = RELEASES + "latest"


class ReleaseNotes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif dict(attrs).get("data-test-selector") == "body-content":
                self.depth = 1
        elif self.depth and tag == "li":
            self.parts.append("\n• ")
        elif self.depth and tag in ("br", "p", "pre", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)


def parse_release(url, html, current=VERSION):
    prefix = RELEASES + "tag/"
    if not url.startswith(prefix):
        raise ValueError("Unexpected release URL")
    tag = url[len(prefix):]
    if not re.fullmatch(r"[vV]?[0-9]{1,6}(?:\.[0-9]{1,6}){1,3}", tag):
        return None

    def number(version):
        parts = tuple(map(int, version.lstrip("vV").split(".")))
        return parts + (0,) * (4 - len(parts))

    if number(tag) <= number(current):
        return None
    parser = ReleaseNotes()
    parser.feed(html)
    notes = "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
    return dict(version="v" + tag.lstrip("vV"), notes=notes or "请前往 GitHub 查看更新日志。")


def check_update():
    request = Request(LATEST, headers={"User-Agent": "HNIUClient/" + VERSION})
    with urlopen(request, timeout=8) as response:
        return parse_release(response.url, response.read(2_000_000).decode("utf-8", "replace"))
