"""Clean-up for Commons metadata text."""
from __future__ import annotations

import re

# Commons "ObjectName" often carries the {{label}} template output of Wikidata, e.g.
#   French: Berger gardant ses moutons label QS:Lfr,"Berger ..." label QS:Len,"..."
# or the {{title}} template output: ... title QS:P1476,fr:"La Crucifixion "
# Prefer the quoted P1476 title; otherwise keep the text before the first "label QS:" and
# drop a leading language name.
LANGUAGES = ("English|French|German|Dutch|Italian|Spanish|Russian|Polish|Swedish|Danish|Japanese|"
             "Portuguese|Catalan|Czech|Hungarian|Norwegian|Finnish|Ukrainian|Romanian|Kotava|Tahitian")
_P1476 = re.compile(r'title QS:P1476,[a-z-]+:"([^"]+)"')
_QS = re.compile(r"\s*label QS:.*$", re.S)
_LANG = re.compile(rf"^(?:{LANGUAGES})\s*:\s+")


def clean_title(t: str) -> str:
    m = _P1476.search(t)
    if m and m.group(1).strip():
        return m.group(1).strip()
    t = re.sub(r"\s*title QS:.*$", "", _QS.sub("", t), flags=re.S).strip()
    return _LANG.sub("", t).strip() or t


_EMAIL = re.compile(r"\(?\s*(?:mail me\s*)?\(?[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\)?")


def clean_author(a: str) -> str:
    """Drop e-mail addresses that photographers put in their Commons credit line (the full
    credit stays on the Commons page, which the manifest links)."""
    out = re.sub(r"\s{2,}", " ", _EMAIL.sub("", a)).strip(" ;,.")
    return out or "see the Commons page"
