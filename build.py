# /// script
# requires-python = ">=3.10"
# dependencies = ["wordfreq==3.1.1"]
# ///
"""Build docs/index.html from template.html and the word lists. Run: uv run build.py

Fetches two pinned npm packages for word data, so it needs network access.
Changing the common list changes the puzzle for every date.
"""
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path

from wordfreq import zipf_frequency

HERE = Path(__file__).resolve().parent
OUT = HERE / "docs" / "index.html"
NPM = "https://registry.npmjs.org/{0}/-/{0}-{1}.tgz"

COMMON_MIN_ZIPF = 3.1
EXTRA_MIN_ZIPF = 1.3
SCOWL = re.compile(r"/(english|british)-words-(10|20|35|40|50)\.json$")
SHAPE = re.compile(r"^[a-z]{4,16}$")
BLOCKED = re.compile(
    r"fuck|shit|cunt|nigg|fagg|^fags?$|rape|rapist|slut|whore|bitch|wank|^cocks?$|^dicks?$|piss"
    r"|^tits?$|^spic|^coon|^kike|^dyke|retard|porn|penis|vagina|bastard|semen|orgasm|molest|^arse"
    r"|^twat|^negro|genocid|suicid|incest|paedo|pedo|^(some|any|every)ones$"
)
ALLOWED = set("grape grapes drape drapes scrape scraped scrapes spice spices spicy torpedo".split())


def npm_json(name, version, wanted):
    """Union of the word arrays in the package files whose path matches `wanted`."""
    with urllib.request.urlopen(NPM.format(name, version)) as r:
        data = r.read()
    words = set()
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for m in tar.getmembers():
            if wanted.search(m.name):
                words |= set(json.load(tar.extractfile(m)))
    return words


def usable(w):
    return SHAPE.match(w) and (w in ALLOWED or not BLOCKED.search(w))


def main():
    big = npm_json("an-array-of-english-words", "2.0.0", re.compile(r"/index\.json$"))
    scowl = npm_json("wordlist-english", "1.2.1", SCOWL)
    freq = {w: zipf_frequency(w, "en") for w in big if usable(w)}
    common = sorted(w for w, z in freq.items() if w in scowl and z >= COMMON_MIN_ZIPF)
    taken = set(common)
    extra = sorted(w for w, z in freq.items() if z >= EXTRA_MIN_ZIPF and w not in taken)
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = html.replace("@@COMMON@@", " ".join(common)).replace("@@EXTRA@@", " ".join(extra))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"docs/index.html: {len(common)} common words, {len(extra)} bonus words")


if __name__ == "__main__":
    main()
