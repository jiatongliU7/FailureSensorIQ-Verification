"""Check the text-free comparison without a GPU."""

import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent


def read(path):
    return json.loads((root / path).read_text())


s = read("summary.json")
r = read("paired.json")
docs = {i["id"]: i for i in read("sources.json")}
old = {i["id"]: i for i in read("../2026-12-17-pump80-l4/cloud_expanded.json")}
assert len(r) == len(docs) == len(old) == len(set(i["id"] for i in r)) == 80
for x in r:
    q = x["id"]
    assert x["prior"] == old[q]["verdict"] and x["reference"] == old[q]["reference"]
    assert x["simulation"] == old[q]["simulation"]
    assert len(set(docs[q]["first_candidates"])) == 25
    assert (
        len(set(d["id"] for d in docs[q]["selected"]))
        == x["selected"]
        == 5 * x["rounds"]
    )
    assert x["verified_extractions"] == sum(x["sources"].values())
assert Counter(x["current"] for x in r) == s["counts"]
assert sum(x["calls"] for x in r) == s["model_attempts"]
assert sum(x["rounds"] == 2 for x in r) == s["followups"]
assert sum(x["bodies"] > 0 for x in r) == s["claims_with_body"]
valid = [x for x in r if "ERROR" not in (x["current"], x["prior"])]
assert len(valid) == s["both_completed"]
assert sorted(s["changed_valid"]) == sorted(
    x["id"] for x in valid if x["current"] != x["prior"]
)
for k in ["prior", "current"]:
    print(
        k,
        sum(x[k] == x["reference"] for x in r),
        "of 80, paired",
        sum(x[k] == x["reference"] for x in valid),
        "of",
        len(valid),
    )
print("Verified", len(r), "pairs")
