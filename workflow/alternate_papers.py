"""Check alternate public OpenAlex locations for articles missing PDF text."""

import hashlib
import json
import re
import time


from .acquire_pump import OUT, fetch_public_pdf, pdf_document

# Import after the source checkout bootstrap.
from literature_agent.transport import Transport


def main():
    missing = {
        a["id"].split("/")[-1]: (path, a)
        for path in (OUT / "papers").glob("*.json")
        if (a := json.loads(path.read_text()))["result"] != "pdf"
    }
    keys = list(missing)
    for start in range(0, len(keys), 20):
        query = (
            "https://api.openalex.org/works?filter=openalex_id:"
            + "%7C".join(keys[start : start + 20])
            + "&select=id,locations&per_page=20"
        )
        results = Transport(18).json(query)["results"]
        for record in results:
            path, a = missing[record["id"].split("/")[-1]]
            seen = {a["url"].replace("http:", "https:")}
            for loc in record["locations"]:
                url = (loc.get("pdf_url") or "").replace("http:", "https:")
                if not url or url in seen or not loc.get("is_oa"):
                    continue
                seen.add(url)
                try:
                    raw, final = fetch_public_pdf(url, timeout=14, max_bytes=30000000)
                    pdf = pdf_document(raw, a["title"], final, 200)
                    words = set(re.findall("[a-z]{4,}", a["title"].lower()))
                    first = " ".join(pdf["sentences"][:70]).lower()
                    if (
                        len(" ".join(pdf["sentences"])) < 1500
                        or sum(w in first for w in words) < len(words) * 0.6
                    ):
                        continue
                    a.update(
                        document=pdf,
                        result="pdf",
                        alternate=url,
                        sha256=hashlib.sha256(raw).hexdigest(),
                    )
                    path.write_text(json.dumps(a, ensure_ascii=False))
                    print(a["id"], "OK", flush=True)
                    break
                except Exception as exc:
                    print(a["id"], str(exc)[:100], flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
