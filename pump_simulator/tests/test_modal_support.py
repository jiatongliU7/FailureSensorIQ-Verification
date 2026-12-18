"""Matrix-only regression against p83_matrices.m, without any ODE integration."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
from cell_modes import matrix_poles


class SupportMatrixTest(unittest.TestCase):
    def matrices(self, reduction):
        structure = dict(
            rotorMass_kg=12., housingMass_kg=35., rotorTransverseInertia_kg_m2=.08,
            housingTransverseInertia_kg_m2=.6, rotorPolarInertia_kg_m2=.1,
            supportStations_m=[-1., 1.], bearingStations_m=[],
            supportStiffnessTotal_N_m=np.array([[100., 20.], [20., 200.]]),
            supportDampingTotal_Ns_m=np.diag([4., 6.]),
        )
        c = dict(structure=structure, operating={"speed_rad_s": 270.},
                 coupling={"enabled": False, "station_m": 0.},
                 impeller={"hydraulicEnabled": False, "station_m": 0.})
        if reduction is not None:
            c["mount"] = {"stiffnessReduction": reduction}
        return matrix_poles(c, np.array([0., 1.]), np.zeros((2, 16)))

    def test_station_and_axis_specific_reduction(self):
        base = self.matrices(np.zeros((2, 2)))
        actual = self.matrices([[.75, 0.], [0., 0.]])
        # First station scales X by 0.5 on both sides. Second is unchanged.
        k = np.asarray(actual["mean_K"])
        np.testing.assert_allclose(k[4:6, 4:6], [[62.5, 15.], [15., 200.]])
        self.assertAlmostEqual(k[4, 7], 37.5)
        self.assertEqual(actual["mean_C_with_gyro"], base["mean_C_with_gyro"])

    def test_legacy_input_without_mount_matches_zero_reduction(self):
        self.assertEqual(self.matrices(None)["mean_K"], self.matrices(np.zeros((2, 2)))["mean_K"])

    def test_invalid_support_metadata_is_refused(self):
        for reduction in ([[0., 0.]], [[1.2, 0.], [0., 0.]], [[np.nan, 0.], [0., 0.]]):
            with self.subTest(reduction=reduction), self.assertRaisesRegex(ValueError, "stiffnessReduction"):
                self.matrices(reduction)
