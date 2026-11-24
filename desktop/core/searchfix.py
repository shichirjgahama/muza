import re

_EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,./`"
_RU = "йцукенгшщзхъфывапролджэячсмитьбю.ё"

def _mk(src, dst):
    m = {}
    for a, b in zip(src, dst):
        m[ord(a)] = b
        if a.isalpha(): m[ord(a.upper())] = b.upper()
    return m

TO_RU, TO_EN = _mk(_EN, _RU), _mk(_RU, _EN)
_URL = re.compile(r"https?://\S+"); _NUM = re.compile(r"^\s*\d+[.)]\s*")


def clean(q):
    q = re.sub(r"[\(\)\[\]\"“”«»]", " ", q)
    q = re.sub(r"\b(feat|ft)\b\.?.*", "", q, flags=re.I)
    return re.sub(r"\s+", " ", q).strip()


def query_variants(q):

    out = []
    for v in (q.strip(), clean(q), q.translate(TO_RU), q.translate(TO_EN)):
        v = v.strip()
        if v and v.lower() not in [x.lower() for x in out]: out.append(v)
    return out[:4]


def parse_track_line(line):

    s = _NUM.sub("", _URL.sub("", line)).strip(" \t-–,")
    parts = re.split(r"\s*(?:,|[-–])\s+", s, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip(): return parts[0].strip(), parts[1].strip()
    return None, s
