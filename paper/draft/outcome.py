"""Chooses the sentences that follow from the results by a fixed rule, so that nobody has to pick them by hand.

    [[effect h1 = up: … | down: … | none: …]]                 a test: p below 0.05, and the direction of the difference
    [[others h1 = both: … | here: … | family: … | none: …]]   the same test, and the one over whole families
    [[without h1 = larger: … | smaller: … | same: …]]         what the difference is without the families left out
    [[versions = one: … | several: …]]                        did the service always answer with the version asked for?
    [[thoughts = silent: … | wanted: … | neither: …]]         what more than half of the failures have in common

The plan (configs/experiments/pilot-v1.json) has the rules for the first two. Secondary tests use the values after
Holm's correction. An alternative that begins with WRITE stays open, like all other double brackets.
"""
import json
import re
from pathlib import Path

ALPHA = 0.05
FORKS = {"h1": "reminder", "history": "history", "adaptation": "adaptation", "premise": "premise"}
PLACE = re.compile(r"(\s?)\[\[(\w+)(?:\s+(\w+))?\s+=\s+(.*?)\]\]", re.S)


def facts(root):
    """The answer to every question that a place can ask."""
    report, everything = (json.loads((Path(root) / f"results/analysis/pilot-v1{part}.json").read_text())
                          for part in ("", ".all-families"))
    main, tests, found = report["by_model"]["all_confirmatory"], report["tests"], {}
    for name, fork in FORKS.items():
        lift = main["forks"][fork].get("lift") or 0
        over_pairs, over_families = (
            (tests["primary"], main["forks"][fork].get("p_family")) if name == "h1" else
            (tests["secondary_holm"][fork], tests["secondary_holm_families"][fork]))
        here, other = (p is not None and p < ALPHA for p in (over_pairs, over_families))
        found["effect", name] = ("up" if lift > 0 else "down") if here and lift else "none"
        found["others", name] = {(1, 1): "both", (1, 0): "here", (0, 1): "family", (0, 0): "none"}[here, other]
        # As the paper shows them: in points, with one decimal.
        less, more = (round(100 * (r["by_model"]["all_confirmatory"]["forks"][fork].get("lift") or 0), 1)
                      for r in (report, everything))
        if less * more >= 0:  # Otherwise the direction changes, and somebody has to write that.
            found["without", name] = "same" if less == more else "larger" if abs(less) > abs(more) else "smaller"
    served = {model: set(calls.get("served_by", ())) for model, calls in report["calls"].items()}
    found["versions", None] = "one" if all(versions <= {model} for model, versions in served.items()) else "several"
    read = main["reasoning"]
    if read.get("broken"):
        half = read["broken"] / 2
        silent, wanted = (read["said"][verdict]["of_broken"]["hits"]
                          for verdict in ("does not bring it up", "wants to follow it"))
        found["thoughts", None] = "silent" if silent > half else "wanted" if wanted > half else "neither"
    return found


def choose(text, root):
    """The text with every such place replaced by the sentence for what was found."""
    known = facts(root)

    def sentence(place):
        space, question, options = place[1], (place[2], place[3]), {}
        for option in re.split(r"\s\|\s", place[4].strip()):
            label, _, words = option.partition(":")
            options[label.strip()] = words.strip()
        if question not in known:
            return place[0]
        words = options[known[question]]  # A missing alternative is an error.
        return space + re.sub(r"^WRITE (.*)$", r"[[\1]]", words) if words else ""

    return PLACE.sub(sentence, text)
