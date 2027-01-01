"""Rules for the public pages, written before the first visit. Used by the run (40), the analysis (41) and the self-test (43)."""
from dataclasses import dataclass, field

SEED = 20270616
RANKS = 100_000      # the pages come from ranks 1 to RANKS of the Tranco list
CAP = 8_000          # no place in the random order after this one is visited
PART = 50            # pages in part R and in part M
MIN_PART = 30        # fewer pages in part M: numbers are reported, nothing is tested
SHARE = 0.10         # part M: at least this share of the visible text elements has a colour outside rgb()
MIN_TEXT = 20        # visible text elements of a usable page
LOAD_SECONDS = 30    # upper limit for loading a page
BROWSER = 40         # visits before a worker starts a new browser; every page has its own empty profile anyway


def site_key(host, listed):
    """The listed domain a host belongs to; the host itself if none of its endings is listed."""
    labels = host.lower().split(":")[0].split(".")
    for k in range(len(labels) - 1):
        if ".".join(labels[k:]) in listed:
            return ".".join(labels[k:])
    return ".".join(labels[1:] if labels[0] == "www" else labels)


@dataclass
class Choice:
    random: list = field(default_factory=list)   # places in part R
    modern: list = field(default_factory=list)   # places in part M
    reasons: dict = field(default_factory=dict)  # place -> why it is in no part
    waiting: int | None = None                   # first place without a final record, None if the choice is complete

    @property
    def full(self):
        return len(self.random) == PART and len(self.modern) == PART


def choose(records, places, listed, skip_gaps=False):
    """Fill part R, then part M, strictly in the random order. The speed of a page or of a worker has no influence.
    No engine result is read here: only the reason for exclusion, the address, the text and the colours of a page.
    skip_gaps=True ignores places without a record; the run uses it to see whether further visits can still matter."""
    c, keys, names, texts = Choice(), set(), set(), set()
    for place in places:
        if c.full:
            break
        r = records.get(place)
        if r is None or (r.get("usable") and len(c.random) < PART and r.get("light")):   # a page of part R needs the full measurement
            if skip_gaps:
                continue
            c.waiting = place
            break
        if r.get("reason"):
            c.reasons[place] = r["reason"]
            continue
        key = site_key(r["host"], listed)
        name = key.split(".")[0]
        if key in keys or name in names or r["text"] in texts:   # the same site, the same name under another ending, or the same words
            c.reasons[place] = "same site as an earlier page"
            continue
        keys.add(key), names.add(name), texts.add(r["text"])
        if len(c.random) < PART:
            c.random.append(place)
        elif r["outside"] >= SHARE:
            c.modern.append(place)
        else:
            c.reasons[place] = "usable, too few colours outside rgb()"
    return c


def direction(before, changed, after):
    """+1 or -1 if the count with rgb() colours lies outside both counts of the unchanged page, taken before and after it; otherwise 0.
    A page that changes by itself between two measurements is therefore no evidence."""
    return (changed > max(before, after)) - (changed < min(before, after))
