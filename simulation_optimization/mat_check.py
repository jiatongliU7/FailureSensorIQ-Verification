"""Complete observe() regression for both MATLAB 7.3 inputs. Local CPU only."""

import csv
import json
import sys
from pathlib import Path

from benchmark import clock, write
import h5py

import original_features
import shared_features


def extract(path):
    with h5py.File(path, "r") as f:
        t = f["t"][0, :]
        state = f["state"][:].T
        acc = f["acceleration"][:].T
        attrs = ["ballCount", "pitchDiameter_m", "ballDiameter_m", "contactAngle_rad"]
        b = {key: float(f[f["c/bearing/" + key][0, 0]][0, 0]) for key in attrs}
        c = {
            "bearing": [b],
            "structure": {
                "bearingStations_m": f["c/structure/bearingStations_m"][:].ravel()
            },
            "operating": {"speed_rad_s": float(f["c/operating/speed_rad_s"][0, 0])},
        }
    return c, t, state, acc


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=True, parents=True)
    records = list(csv.DictReader((root / "signals.csv").open()))
    metrics = []
    for j, r in enumerate(records):
        if r["format"] != "mat":
            continue
        path = (root / r["path"]).resolve()
        assert path.is_relative_to(root.resolve())
        data = extract(path)
        result = {}
        for mod in [original_features, shared_features]:
            t = clock()
            ans = mod.observe(*data)
            dt = clock() - t
            result[mod.__name__] = ans
            print(j, mod.__name__, dt, flush=True)
        assert json.dumps(
            result["original_features"], sort_keys=True, allow_nan=False
        ) == json.dumps(ans, sort_keys=True, allow_nan=False)
        for k, v in ans["features"].items():
            metrics.append(
                dict(
                    id=j,
                    group=r["group"],
                    name=k,
                    original=result["original_features"]["features"][k],
                    shared=v,
                )
            )
        del data
    assert len(metrics) == 34
    write(out / "local_mat_check.csv", metrics)
