import tempfile
import unittest
from pathlib import Path

import h5py
import numpy as np

import benchmark as b
import original_features as old
import shared_features as new


class Regression(unittest.TestCase):
    def test_rfft(self):
        for n in (1000, 1001, 4093, 256171):
            x = np.random.default_rng(n).normal(size=(4, n)).astype("float64")
            a = b.transform(x.copy(), "numpy")
            y = b.transform(x.copy(), "scipy")
            self.assertEqual(y.shape, (4, n // 2 + 1))
            np.testing.assert_allclose(y, a, atol=1e-10, rtol=1e-10)

    def test_missing_and_extra_endpoint(self):
        for schema, omit in [
            ("full-saved-sensor-waveforms-v1", True),
            ("nom-51k-antialias-v1", False),
        ]:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "s.h5"
                with h5py.File(file, "w") as f:
                    f.attrs.update(schema=schema, actual_sample_rate_Hz=51200.0)
                    for j in (1, 2):
                        for axis in "xy":
                            f[f"vibration/station{j}_{axis}_m_s2"] = np.arange(
                                129, dtype="float64"
                            )
                _, x = b.read(
                    dict(
                        file=file,
                        format="h5",
                        fft_samples=129 - int(omit),
                        sample_rate_Hz=51200,
                    )
                )
                self.assertEqual(x[0, -1], 128 - int(omit))

    def test_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.mat"
            with h5py.File(file, "w") as f:
                f["t"] = np.arange(33, dtype=float)[None, :] / 32768
                f["c/structure/bearingStations_m"] = np.array([0.25, 0.5])
                f["acceleration"] = np.broadcast_to(np.arange(9)[:, None], (9, 33))
            fs, x = b.read(
                dict(file=file, format="mat", fft_samples=32, sample_rate_Hz=32768)
            )
            np.testing.assert_array_equal(x[:, 0], [5.75, 3.5, 7.5, 2])
            self.assertEqual(fs, 32768)

    def test_xy(self):
        for n in (32768, 32769):
            x = np.random.default_rng(n).normal(size=(n, 2))
            y, f, a = new.envelope_peaks(x, 32768, 140)
            self.assertEqual(y, old.envelope_peaks(x, 32768, 140)[0])
            self.assertEqual(
                new.select_peaks(f, a, 140, 0), old.envelope_peaks(x, 32768, 140, 0)[0]
            )


if __name__ == "__main__":
    unittest.main()
