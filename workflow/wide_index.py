"""Select traceable passages, then search a separate reserve only on follow-up."""

import re
from .wide_search import (
    W,
    read,
    CLAIMS,
    queries,
    digest,
    save,
)
from .pump_batch import plan_queries, normalize_claim, chunks, key, LocalSearch

EXCLUDE = re.compile(
    r"\b(ecmo|ventricular assist|blood pump|extracorporeal|cardiopulmonary|hemodialysis|patients?|pediatric|cardiac|heart transplant)\b",
    re.I,
)


def passage(d, query):
    if EXCLUDE.search(d["title"]):
        return None
    for folder in ("xml", "papers"):
        p = W / folder / (key(d) + ".json")
        if not p.exists():
            continue
        item = read(p)
        if item["result"] not in ("pdf", "xml"):
            continue
        source = item["document"]
        parts = chunks(source, 1900)
        ranked = LocalSearch(parts).search(query, 12)
        ids = []
        size = 0
        for part in ranked:
            length = sum(map(len, part["sentences"]))
            if size + length <= 6500:
                ids.extend(part["original_ids"])
                size += length
        if not ids:
            continue
        seq = sorted(set(ids))
        text = [source["sentences"][i] for i in seq]
        return dict(
            d,
            sentences=text,
            locators=[source["locators"][i] for i in seq],
            text_source=source["text_source"],
            content_sha256=digest(text),
            selected_ids=seq,
            fulltext_url=source["url"],
        )
    if not d["sentences"]:
        return None
    subset = chunks(d, 6500)
    if len(subset) > 1 or len(" ".join(d["sentences"])) > 6900:
        chosen = LocalSearch(subset).search(query, 1)
        if not chosen or sum(map(len, chosen[0]["sentences"])) > 6900:
            return None
        part = chosen[0]
        d = dict(
            d,
            sentences=part["sentences"],
            locators=[d["locators"][i] for i in part["original_ids"]],
            content_sha256=digest(part["sentences"]),
        )
    return d


def build(c):
    q = c["question_id"]
    raw = read(W / "pools" / (q + ".json"))
    assert 20 <= len(raw["first"]) <= 30
    a, b = queries(c)
    record = dict(
        id=q,
        query=a,
        alternate=b,
        initial_count=len(raw["first"]),
        reserve_count=len(raw["follow"]),
    )
    for stage in ("first", "follow"):
        candidates = []
        for d in raw[stage]:
            row = passage(d, a + " " + b)
            if row:
                candidates.append(row)
        record[stage] = candidates
    save(W / "selected" / (q + ".json"), record)
    print(q, len(record["first"]), len(record["follow"]), flush=True)


class AdaptiveIndex:
    name = "local"

    def __init__(self, claims):
        self.pools = {}
        self.claims = {}
        self.prefixes = []
        for c in claims:
            row = read(W / "selected" / (c["question_id"] + ".json"))
            base = plan_queries(normalize_claim(c), 1)[0]
            if row["query"] != base or base in self.pools:
                raise ValueError(base)
            self.claims[base] = c
            self.pools[base] = (
                row,
                LocalSearch(row["first"]),
                LocalSearch(row["follow"]),
            )
        self.prefixes = sorted(self.pools, key=len, reverse=True)

    def search(self, query, limit):
        base = next(x for x in self.prefixes if query == x or query.startswith(x + " "))
        row, first, reserve = self.pools[base]
        follow = query != base
        index = reserve if follow else first
        expanded = query + " " + row["alternate"]
        ranked = index.search(expanded, 50)
        fault = self.claims[base]["fault"]
        terms = {
            "bearing damage": r"bearing",
            "bearing wear": r"bearing",
            "damaged impeller": r"impeller",
            "eccentric impeller": r"impeller|eccentric",
            "misalignment": r"misalign",
            "mounting fault": r"mounting|looseness|loose bolt",
            "unbalance": r"unbalanc|imbalanc",
            "damaged seals": r"seal(?:s|ing)?\b",
        }

        def score(d):
            text = (d["title"] + " " + " ".join(d["sentences"])).lower()
            scope = bool(re.search(terms[fault], text))
            return (
                scope,
                d["retrieval_score"] * (1.18 if d["text_source"] != "abstract" else 1),
            )

        ranked = [
            d
            for d in ranked
            if "pump" in (d["title"] + " " + " ".join(d["sentences"])).lower()
        ]
        ranked.sort(key=score, reverse=True)
        return ranked[: min(5, limit)]


if __name__ == "__main__":
    for claim in CLAIMS:
        build(claim)
