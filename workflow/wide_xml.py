"""Use the public Europe PMC article body for open access records."""

import re
import time
from xml.etree import ElementTree
from .wide_search import W, CLAIMS, read, save
from .pump_batch import key
from literature_agent.documents import document, sentences
from literature_agent.transport import Transport


def get_body(d):
    pmc = d.get("pmc", "")
    if not re.fullmatch(r"PMC[0-9]+", pmc):
        return
    p = W / "xml" / (key(d) + ".json")
    if p.exists():
        return
    url = f"https://pmc-oa-opendata.s3.amazonaws.com/{pmc}.1/{pmc}.1.xml"
    try:
        raw = Transport(18).request(url, max_bytes=16000000)
        tree = ElementTree.fromstring(raw)
        doi = tree.findtext('.//article-id[@pub-id-type="doi"]')
        if d.get("doi") and (doi or "").lower() != d["doi"].lower():
            raise ValueError("Mismatched article DOI")
        body = tree.find(".//body")
        if body is None:
            raise ValueError("Missing article body")
        parts = []
        loc = []
        for i, paragraph in enumerate(body.iter("p")):
            for sentence in sentences(" ".join("".join(paragraph.itertext()).split())):
                parts.append(sentence)
                loc.append(dict(paragraph=i, sentence_id=len(loc)))
        if len(" ".join(parts)) < 1500:
            raise ValueError("Insufficient body")
        text = document(
            d["id"], d["title"], parts, url=url, text_source="xml_body", locators=loc
        )
        save(p, dict(result="xml", document=text))
        print(pmc, len(parts), flush=True)
    except Exception as e:
        print(pmc, type(e).__name__, flush=True)


if __name__ == "__main__":
    (W / "xml").mkdir(exist_ok=True)
    seen = set()
    from concurrent.futures import ThreadPoolExecutor

    executor = ThreadPoolExecutor(4)
    for c in CLAIMS:
        p = W / "pools" / (c["question_id"] + ".json")
        while not p.exists():
            time.sleep(3)
        pool = read(p)
        for d in pool["first"] + pool["follow"]:
            if not d.get("pmc") or d["id"] in seen:
                continue
            seen.add(d["id"])
            executor.submit(get_body, d)
    executor.shutdown()
