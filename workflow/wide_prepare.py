"""Prepare a wide evidence snapshot before allocating a GPU."""

import logging
import subprocess
import sys
from .wide_search import W, CLAIMS, acquire, read
from .wide_fallback import supplement


def main():
    logging.disable(logging.WARNING)
    for folder in ("queries", "pools", "papers", "selected", "xml"):
        (W / folder).mkdir(parents=True, exist_ok=True)
    openalex = True
    for c in CLAIMS:
        if openalex:
            try:
                acquire(c)
            except RuntimeError as exc:
                if "429" in str(exc):
                    openalex = False
                print(
                    "Switching provider for",
                    c["question_id"],
                    type(exc).__name__,
                    flush=True,
                )
        supplement(c)
        row = read(W / "pools" / (c["question_id"] + ".json"))
        if not 20 <= len(row["first"]) <= 30:
            raise ValueError("Initial pool outside requested range")
    for name in ("wide_papers", "wide_xml", "wide_index", "wide_preflight"):
        subprocess.run([sys.executable, "-m", "workflow." + name], check=True)


if __name__ == "__main__":
    main()
