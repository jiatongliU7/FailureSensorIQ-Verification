"""Supplement a partially acquired OpenAlex snapshot using Crossref and Europe PMC."""

import re
import time
from html import unescape
from urllib.parse import urlencode
from .wide_search import W, CLAIMS, queries, read, save, digest, deduplicate
from literature_agent.documents import document
from literature_agent.transport import Transport


def plain(text):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def lookup(query, source):
    path = W / "queries" / (source + "-" + digest(query) + ".json")
    if path.exists():
        return read(path)
    docs = []
    if source == "crossref":
        url = "https://api.crossref.org/works?" + urlencode(
            {
                "query.bibliographic": query,
                "filter": "has-abstract:true,type:journal-article",
                "rows": 25,
                "select": "DOI,title,abstract,link",
            }
        )
        for r in Transport(24).json(url)["message"]["items"]:
            doi = r["DOI"].lower()
            title = plain((r.get("title") or [""])[0])
            body = plain(r.get("abstract"))
            if not title or not body or re.search("retract(ed|ion)", title, re.I):
                continue
            pdf = next(
                (
                    a["URL"]
                    for a in r.get("link", [])
                    if a.get("content-type") == "application/pdf"
                    and a.get("URL", "").startswith("https://")
                ),
                "",
            )
            docs.append(
                document(
                    "doi:" + doi,
                    title,
                    body,
                    doi=doi,
                    url="https://doi.org/" + doi,
                    provider=source,
                    pdf_url=pdf,
                )
            )
    else:
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(
            dict(query=query, resultType="core", format="json", pageSize=25)
        )
        for r in Transport(24).json(url)["resultList"]["result"]:
            title = plain(r.get("title"))
            body = plain(r.get("abstractText"))
            if not title or not body or re.search("retract(ed|ion)", title, re.I):
                continue
            pmc = r.get("pmcid", "")
            pdf = next(
                (
                    a["url"]
                    for a in r.get("fullTextUrlList", {}).get("fullTextUrl", [])
                    if a.get("documentStyle") == "pdf"
                    and a.get("availabilityCode") == "OA"
                ),
                "",
            )
            doi = r.get("doi", "")
            docs.append(
                document(
                    "epmc:" + r["source"] + ":" + r["id"],
                    title,
                    body,
                    doi=doi,
                    url="https://doi.org/" + doi
                    if doi
                    else "https://europepmc.org/article/" + r["source"] + "/" + r["id"],
                    provider=source,
                    pdf_url=pdf,
                    pmc=pmc if r.get("isOpenAccess") == "Y" else "",
                )
            )
    save(path, docs)
    return docs


def supplement(c):
    path = W / "pools" / (c["question_id"] + ".json")
    if (
        path.exists()
        and len(read(path)["first"]) >= 20
        and len(read(path)["follow"]) >= 5
    ):
        return
    a, b = queries(c)
    q = (
        '"centrifugal pump" AND ('
        + c["fault"].split()[-1]
        + ' OR "'
        + c["sensor"]
        + '") AND HAS_ABSTRACT:Y AND OPEN_ACCESS:Y'
    )
    base = lookup(a, "crossref")
    extra = lookup(q, "epmc")
    first = deduplicate(extra[:7] + base + extra[7:])[:25]
    more = deduplicate(first + extra[7:] + lookup(b, "crossref"))[len(first) :][:25]
    if len(first) < 20 or len(more) < 5:
        raise ValueError("Too few candidates")
    save(path, dict(first=first, follow=more, queries=[a, b, q]))
    print(c["question_id"], len(first), len(more), flush=True)


if __name__ == "__main__":
    for c in CLAIMS:
        for attempt in range(4):
            try:
                supplement(c)
                break
            except Exception as e:
                print(c["question_id"], type(e).__name__, str(e)[:80], flush=True)
                time.sleep(3 + attempt * 3)
