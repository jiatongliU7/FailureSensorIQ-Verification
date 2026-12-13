"""Audit the published run with only the Python standard library."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from summarize import read, summary


def verify():
    root = Path(__file__).resolve().parent
    results = root / "results"
    expected = {
        "runs": 33,
        "timeline": 1881,
        "validation": 58,
        "reader_check": 58,
        "paired_envelope": 57,
        "local_mat_check": 34,
        "replay": 72,
    }
    for name, count in expected.items():
        if len(read(results / (name + ".csv"))) != count:
            raise ValueError("Unexpected row count: " + name)
    checks = read(results / "validation.csv")
    assert all(row["exact"] == "True" and float(row["max_abs"]) == 0 for row in checks)
    assert sum(int(row["bins"]) for row in checks if row["primary"] == "1") == 35611172
    assert all(
        row["data_equal"] == "True" for row in read(results / "reader_check.csv")
    )
    assert all(
        row["original"] == row["shared"]
        for row in read(results / "local_mat_check.csv")
    )
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        for name in ("validation", "runs", "timeline", "paired_envelope"):
            shutil.copyfile(results / (name + ".csv"), out / (name + ".csv"))
        summary(out)
        assert read(out / "summary.csv") == read(results / "summary.csv")
    print("Archived result checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    verify()
