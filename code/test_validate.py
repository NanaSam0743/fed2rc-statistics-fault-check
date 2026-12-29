"""Phase 1.1 + 1.1.1 step-0 validation regression tests (K=4, C=2 synthetic).

Run:  python -m unittest test_validate -v     (from inside code/)
Also collectable by pytest if available.
"""
import copy
import unittest

import numpy as np

import validate as VAL

K, C = 4, 2


def honest_client(seed=0, n_per_class=3):
    rng = np.random.default_rng(seed)
    y = np.repeat(np.arange(C), n_per_class)
    Z = rng.random((len(y), K))
    A = Z.T @ Z
    B = Z.T @ np.eye(C)[y]
    counts = np.bincount(y, minlength=C).astype(float)
    return [A, B, len(y), counts]


def federation(n=6):
    return [honest_client(seed=i) for i in range(n)]


class TestValidateClient(unittest.TestCase):
    def test_honest_accepted_with_record(self):
        rec = VAL.validate_client(honest_client(), K, C, client_id="c0")
        self.assertTrue(rec["accepted"])
        self.assertEqual(rec["client_id"], "c0")
        self.assertEqual(rec["stage"], "input_validation")
        self.assertEqual(rec["reason_code"], "ok")

    def test_A_nan_in_B_rejected(self):
        c = honest_client(); c[1][0, 0] = np.nan
        rec = VAL.validate_client(c, K, C, client_id=1)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "nonfinite_B")

    def test_B_nan_in_A_rejected(self):
        c = honest_client(); c[0][0, 1] = np.nan
        rec = VAL.validate_client(c, K, C, client_id=2)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "nonfinite_A")

    def test_inf_rejected(self):
        c = honest_client(); c[0][1, 1] = np.inf
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "nonfinite_A")

    def test_C_wrong_shapes_rejected(self):
        c = honest_client(); c[0] = np.eye(3)
        rec = VAL.validate_client(c, K, C)
        self.assertEqual(rec["reason_code"], "malformed_shape_A")
        self.assertEqual(rec["metadata"]["expected_shape"], [K, K])
        self.assertEqual(rec["metadata"]["actual_shape"], [3, 3])
        c = honest_client(); c[1] = np.zeros((K, 3))
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "malformed_shape_B")
        c = honest_client(); c[3] = np.array([3.0, 3.0, 0.0])
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "malformed_shape_counts")

    def test_D_count_mismatch_internal_consistency(self):
        c = honest_client(); c[3] = np.array([999.0, 0.0])  # n=6
        rec = VAL.validate_client(c, K, C, client_id=3)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "count_sum_mismatch")
        self.assertIn("internal count inconsistency", rec["reason"])
        self.assertIn("does not authenticate", rec["reason"])
        self.assertEqual(rec["metadata"]["counts_sum"], 999)
        self.assertEqual(rec["metadata"]["n"], 6)

    def test_bad_dtypes_rejected(self):
        for dtype in (object, complex, bool, "<U3"):
            c = honest_client()
            c[0] = c[0].astype(dtype) if dtype != "<U3" else np.full((K, K), "x")
            rec = VAL.validate_client(c, K, C)
            self.assertFalse(rec["accepted"], dtype)
            self.assertEqual(rec["reason_code"], "malformed_dtype_A", dtype)

    def test_bad_counts_and_n_rejected(self):
        cases = [
            (np.array([7.0, -1.0]), 6, "count_negative"),
            (np.array([3.5, 2.5]), 6, "count_noninteger"),
            (np.array([np.nan, 6.0]), 6, "nonfinite_counts"),
            (np.array([3.0, 3.0]), 0, "n_invalid"),
            (np.array([3.0, 3.0]), -6, "n_invalid"),
            (np.array([3.0, 3.0]), 6.5, "n_invalid"),
            (np.array([3.0, 3.0]), np.nan, "nonfinite_n"),
        ]
        for counts, n, code in cases:
            c = honest_client(); c[3] = counts; c[2] = n
            self.assertEqual(VAL.validate_client(c, K, C)["reason_code"], code)

    def test_malformed_container_and_missing(self):
        self.assertEqual(VAL.validate_client("nope", K, C)["reason_code"],
                         "malformed_container")
        self.assertEqual(VAL.validate_client([1, 2], K, C)["reason_code"],
                         "malformed_container")
        c = honest_client(); c[1] = None
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "missing_field")
        c = honest_client(); c[0] = [[1.0] * K] * K  # list, not array
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "malformed_type")

    def test_G_audit_record_fields_no_arrays(self):
        c = honest_client(); c[1][0, 0] = np.nan
        rec = VAL.validate_client(c, K, C, client_id="client-9")
        for field in ("client_id", "accepted", "stage", "reason_code",
                      "reason", "metadata"):
            self.assertIn(field, rec)
        self.assertEqual(rec["client_id"], "client-9")
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["stage"], "input_validation")
        self.assertTrue(rec["reason"])
        for v in rec["metadata"].values():
            self.assertNotIsInstance(v, np.ndarray)


class TestAggregateValidated(unittest.TestCase):
    def test_E_mixed_federation_valid_continue_no_poisoning(self):
        clients = federation(6)
        bad = honest_client(seed=99); bad[1][0, 0] = np.nan
        mixed = [bad] + clients
        out = VAL.aggregate_validated(mixed, np.ones(7), K, C)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["weights"][0], 0.0)  # fail-closed zero weight
        self.assertTrue(np.isfinite(out["A"]).all())
        self.assertTrue(np.isfinite(out["B"]).all())
        ref = VAL.aggregate_validated(clients, np.ones(6), K, C)
        np.testing.assert_allclose(out["A"], ref["A"], rtol=0, atol=1e-12)
        np.testing.assert_allclose(out["B"], ref["B"], rtol=0, atol=1e-12)
        self.assertFalse(out["validation"][0]["accepted"])
        self.assertTrue(all(r["accepted"] for r in out["validation"][1:]))

    def test_F_all_invalid_controlled_failure(self):
        bad1 = honest_client(); bad1[1][0, 0] = np.nan
        bad2 = honest_client(); bad2[0] = np.eye(3)
        out = VAL.aggregate_validated([bad1, bad2], np.ones(2), K, C)
        self.assertEqual(out["status"], "all_rejected")
        self.assertEqual(out["reason_code"], "no_valid_clients")
        self.assertIsNone(out["A"]); self.assertIsNone(out["B"])
        self.assertTrue((out["weights"] == 0).all())
        with self.assertRaises(VAL.InvalidAggregateError):
            VAL.require_valid_aggregate(out["A"], out["B"], K_expected=K, C_expected=C)
        with self.assertRaises(VAL.InvalidAggregateError):
            VAL.require_valid_aggregate(0, 0, K_expected=K, C_expected=C)  # old all-zero agg() output


class TestPipelineIntegration(unittest.TestCase):
    """Defence entry points: invalid -> weight 0 / flagged, no crash,
    valid clients continue.  Imports are heavy (sklearn/sktime)."""

    @classmethod
    def setUpClass(cls):
        import run as R, run2 as R2, run3 as R3, run4 as R4, run5 as R5, run6 as R6
        import run8_joint as R8, run11_loco_stage1 as R11
        import run12_loco_stage1b as R12, run14_loco_stage23 as R14
        from run10_loco_diag import loco_scores
        cls.R, cls.R2, cls.R3, cls.R4, cls.R5, cls.R6, cls.R8 = R, R2, R3, R4, R5, R6, R8
        cls.R11, cls.R12, cls.R14 = R11, R12, R14
        cls.loco_scores = staticmethod(loco_scores)

    def test_nan_B_zero_weight_ours_w(self):
        clients = federation(6)
        clients[0] = copy.deepcopy(clients[0]); clients[0][1][0, 0] = np.nan
        records = []
        w, reasons = self.R4.ours_w(clients, K_expected=K, C_expected=C,
                                     validation_out=records)
        self.assertEqual(w[0], 0.0)
        self.assertIn("nonfinite_B", reasons[0])
        self.assertTrue((w[1:] > 0).all())  # valid clients continue
        self.assertEqual(len(records), 6)
        A, B = self.R.agg(clients, w, C_expected=C, K_expected=K)
        self.assertTrue(np.isfinite(A).all() and np.isfinite(B).all())

    def test_nan_A_feas_psd_no_crash(self):
        c = honest_client(); c[0][0, 1] = np.nan
        reasons, psd = self.R5.feas_psd(c, K_expected=K, C_expected=C)
        self.assertEqual(reasons, ["nonfinite_A"])
        self.assertIsNone(psd)
        info = self.R5.psd_check(c[0], K_expected=K)
        self.assertTrue(info["flag"])
        self.assertEqual(info["numerical"], "invalid_input")

    def test_wrong_shape_combined_w_no_crash(self):
        clients = federation(6)
        clients[0] = [np.eye(3), np.zeros((3, C)), 6, np.array([3.0, 3.0])]
        feas = [self.R5.feas_psd(c, K_expected=K, C_expected=C) for c in clients]
        w, reasons, _, _ = self.R6.combined_w(
            clients, feas, K_expected=K, C_expected=C)
        self.assertEqual(w[0], 0.0)
        self.assertIn("malformed_shape_A", reasons[0])
        self.assertTrue((w[1:] > 0).all())

    def test_count_mismatch_zero_weight(self):
        clients = federation(6)
        clients[0] = copy.deepcopy(clients[0])
        clients[0][3] = np.array([999.0, 0.0])
        w, reasons = self.R4.ours_w(clients, K_expected=K, C_expected=C)
        self.assertEqual(w[0], 0.0)
        self.assertIn("count_sum_mismatch", reasons[0])

    def test_joint_stats_malformed_flagged_no_crash(self):
        c = honest_client(); c[1][0, 0] = np.nan
        st = self.R8.joint_stats(c[0], c[1], c[3], K_expected=K, C_expected=C)
        self.assertEqual(st["numerical"], "invalid_input")
        self.assertEqual(st["validation"]["reason_code"], "nonfinite_B")
        self.assertIn("joint_numerical",
                      self.R8.flags(st, {"tol_range": 10, "tol_slack": 0.02}))

    def test_loco_excludes_malformed(self):
        clients = federation(6)
        base = copy.deepcopy(clients)
        clients[0] = copy.deepcopy(clients[0]); clients[0][0][0, 0] = np.nan
        scores = self.loco_scores(clients, base, list(range(6)), np.ones(6),
                                   K_expected=K, C_expected=C)
        self.assertNotIn(0, scores)
        self.assertEqual(sorted(scores), [1, 2, 3, 4, 5])
        self.assertTrue(all(np.isfinite(v).all() for v in scores.values()))

    def test_all_invalid_agg_controlled_failure(self):
        clients = federation(3)
        for c in clients:
            c[1][0, 0] = np.nan
        w, _ = self.R4.ours_w(clients, K_expected=K, C_expected=C)
        self.assertTrue((w == 0).all())
        with self.assertRaises(VAL.NoValidClientsError) as ctx:
            self.R.agg(clients, w, C_expected=C, K_expected=K)
        self.assertEqual(ctx.exception.record["reason_code"],
                         "no_valid_clients")
        self.assertEqual(ctx.exception.record["stage"], "input_validation")

    def test_solve_pred_refuses_malformed_aggregate(self):
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R4.solve_pred(0, 0, np.zeros((2, K)), C_expected=C)
        A = np.eye(K); B = np.zeros((K, C)); B[0, 0] = np.nan
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R4.solve_pred(A, B, np.zeros((2, K)), C_expected=C)

    def test_clean_federation_unchanged_semantics(self):
        clients = federation(6)
        w, reasons = self.R4.ours_w(clients, K_expected=K, C_expected=C)
        self.assertTrue(all(r == [] or all("outlier" in x for x in r)
                            for r in reasons))
        out = VAL.aggregate_validated(clients, w, K, C)
        A, B = self.R.agg(clients, w, C_expected=C, K_expected=K)
        np.testing.assert_allclose(out["A"], A, rtol=0, atol=1e-12)
        np.testing.assert_allclose(out["B"], B, rtol=0, atol=1e-12)


class TestMaskedArrays111(unittest.TestCase):
    """Phase 1.1.1 Issue 1: masked arrays rejected, masks never discarded."""

    def test_fully_masked_A_rejected(self):
        c = honest_client()
        c[0] = np.ma.array(c[0], mask=np.ones((K, K), bool))
        rec = VAL.validate_client(c, K, C, client_id="m0")
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "masked_array_A")
        self.assertEqual(rec["metadata"]["masked_count"], K * K)
        self.assertEqual(rec["stage"], "input_validation")

    def test_partially_masked_B_rejected(self):
        c = honest_client()
        mask = np.zeros((K, C), bool); mask[0, 0] = True
        c[1] = np.ma.array(c[1], mask=mask)
        rec = VAL.validate_client(c, K, C)
        self.assertEqual(rec["reason_code"], "masked_array_B")
        self.assertEqual(rec["metadata"]["masked_count"], 1)

    def test_masked_nonfinite_entries_rejected(self):
        for field, code in ((0, "masked_array_A"), (1, "masked_array_B")):
            c = honest_client()
            data = c[field].copy(); data.flat[0] = np.nan
            mask = np.zeros(data.shape, bool); mask.flat[0] = True
            c[field] = np.ma.array(data, mask=mask)
            rec = VAL.validate_client(c, K, C)
            self.assertFalse(rec["accepted"])
            self.assertEqual(rec["reason_code"], code)
        c = honest_client()
        c[0] = np.ma.array(np.full((K, K), np.inf),
                           mask=np.ones((K, K), bool))
        self.assertEqual(VAL.validate_client(c, K, C)["reason_code"],
                         "masked_array_A")

    def test_masked_counts_rejected_no_crash(self):
        c = honest_client()
        c[3] = np.ma.array([np.nan, 3.0], mask=[True, False])
        rec = VAL.validate_client(c, K, C)  # previously uncontrolled crash
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "masked_array_counts")

    def test_masked_matrix_and_aggregate_guard(self):
        A = np.ma.array(np.eye(K), mask=np.eye(K, dtype=bool))
        self.assertEqual(VAL.validate_matrix(A, K)["reason_code"],
                         "masked_array_A")
        with self.assertRaises(VAL.InvalidAggregateError) as ctx:
            VAL.require_valid_aggregate(A, np.zeros((K, C)), K_expected=K, C_expected=C)
        self.assertEqual(ctx.exception.record["reason_code"], "masked_array_A")

    def test_masked_client_zero_contribution(self):
        clients = federation(4)
        bad = honest_client(seed=99)
        data = bad[1].copy(); data[0, 0] = np.nan
        mask = np.zeros((K, C), bool); mask[0, 0] = True
        bad[1] = np.ma.array(data, mask=mask)
        out = VAL.aggregate_validated([bad] + clients, np.ones(5), K, C)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["weights"][0], 0.0)
        ref = VAL.aggregate_validated(clients, np.ones(4), K, C)
        np.testing.assert_array_equal(out["A"], ref["A"])
        np.testing.assert_array_equal(out["B"], ref["B"])

    def test_masked_weight_zero(self):
        results = VAL.validate_federation(federation(3), K, C)
        w = np.ma.array([1.0, 1.0, 1.0], mask=[True, False, False])
        eff = VAL.effective_weights(w, results)
        self.assertEqual(eff.tolist(), [0.0, 1.0, 1.0])


class TestAggregationOverflow111(unittest.TestCase):
    """Phase 1.1.1 Issue 2: overflow detected before solve_pred."""

    def big_client(self, scale=1e308):
        return [np.eye(K) * scale, np.zeros((K, C)), 6,
                np.array([3.0, 3.0])]

    def test_intermediate_overflow_structured_failure(self):
        out = VAL.aggregate_validated(
            [self.big_client(), self.big_client()], np.ones(2), K, C)
        self.assertEqual(out["status"], "aggregation_overflow")
        self.assertEqual(out["reason_code"], "aggregation_overflow")
        self.assertIsNone(out["A"]); self.assertIsNone(out["B"])
        self.assertEqual(out["failure"]["stage"], "aggregation")

    def test_large_weight_overflow(self):
        out = VAL.aggregate_validated(
            [honest_client()], np.array([1e308]), K, C)
        self.assertEqual(out["status"], "aggregation_overflow")
        self.assertIsNone(out["A"])

    def test_longdouble_cast_overflow(self):
        c = honest_client()
        c[0] = np.eye(K, dtype=np.longdouble) * np.longdouble("1e4000")
        self.assertTrue(VAL.validate_client(c, K, C)["accepted"])
        out = VAL.aggregate_validated([c], np.ones(1), K, C)
        self.assertEqual(out["status"], "aggregation_overflow")
        self.assertIsNone(out["A"]); self.assertIsNone(out["B"])

    def test_intermediate_overflow_even_if_final_would_cancel(self):
        neg = self.big_client(-1e308)
        out = VAL.aggregate_validated(
            [self.big_client(), self.big_client(), neg], np.ones(3), K, C)
        self.assertEqual(out["status"], "aggregation_overflow")

    def test_normal_aggregation_unchanged(self):
        clients = federation(4)
        out = VAL.aggregate_validated(clients, np.ones(4), K, C)
        self.assertEqual(out["status"], "ok")
        np.testing.assert_array_equal(
            out["A"], sum(c[0] for c in clients))
        np.testing.assert_array_equal(
            out["B"], sum(c[1] for c in clients))


class TestTrustedC111(unittest.TestCase):
    """Phase 1.1.1 Issue 3: C never inferred from untrusted clients."""

    def test_infer_C_expected_refused(self):
        with self.assertRaises(ValueError):
            VAL.infer_C_expected(federation(3))
        with self.assertRaises(ValueError):
            VAL.require_trusted_C(None)

    def test_majority_capture_rejected(self):
        honest = federation(4)  # C=2
        attackers = [[np.eye(K), np.zeros((K, 5)), 5, np.ones(5)]
                     for _ in range(6)]  # majority claims C=5
        results = VAL.validate_federation(honest + attackers, K, C)
        self.assertTrue(all(r["accepted"] for r in results[:4]))
        self.assertTrue(all(not r["accepted"] for r in results[4:]))
        self.assertTrue(all(r["reason_code"] == "malformed_shape_B"
                            for r in results[4:]))

    def test_single_client_self_validation_refused(self):
        c = [np.eye(K), np.zeros((K, 999)), 999, np.ones(999)]
        rec = VAL.validate_client(c, K, C)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "malformed_shape_B")


class TestPipelineHardening111(unittest.TestCase):
    """Phase 1.1.1 pipeline integration: masked/overflow/trusted-C/eligibility."""

    @classmethod
    def setUpClass(cls):
        TestPipelineIntegration.setUpClass.__func__(cls)

    def test_masked_pipeline_paths(self):
        clients = federation(6)
        bad = copy.deepcopy(clients[0])
        mask = np.zeros((K, C), bool); mask[0, 0] = True
        data = bad[1].copy(); data[0, 0] = np.nan
        bad[1] = np.ma.array(data, mask=mask)
        clients[0] = bad
        w, reasons = self.R4.ours_w(clients, K_expected=K, C_expected=C)
        self.assertEqual(w[0], 0.0)
        self.assertIn("masked_array_B", reasons[0])
        self.assertTrue((w[1:] > 0).all())
        feas = [self.R5.feas_psd(c, K_expected=K, C_expected=C)
                for c in clients]
        self.assertEqual(feas[0][0], ["masked_array_B"])
        w, reasons, _, _ = self.R6.combined_w(
            clients, feas, K_expected=K, C_expected=C)
        self.assertEqual(w[0], 0.0)
        st = self.R8.joint_stats(bad[0], bad[1], bad[3],
                                 K_expected=K, C_expected=C)
        self.assertEqual(st["numerical"], "invalid_input")
        self.assertEqual(st["validation"]["reason_code"], "masked_array_B")
        base = federation(6)
        scores = self.loco_scores(clients, base, list(range(6)), np.ones(6),
                                   K_expected=K, C_expected=C)
        self.assertNotIn(0, scores)
        # Defence agg masks the validation-rejected masked client to
        # exactly zero; the undefended baseline path refuses masked
        # contributions structurally.
        A, B = self.R.agg(clients, np.ones(6), C_expected=C, K_expected=K)
        self.assertTrue(np.isfinite(A).all() and np.isfinite(B).all())
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R.agg_undefended_baseline(clients, np.ones(6),
                                           baseline_name='exact')
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R4.solve_pred(np.ma.array(np.eye(K),
                                           mask=np.ones((K, K), bool)),
                               np.zeros((K, C)), np.zeros((2, K)),
                               C_expected=C)

    def test_agg_overflow_and_large_weight(self):
        big = [np.eye(K) * 1e308, np.zeros((K, C)), 6, np.array([3.0, 3.0])]
        with self.assertRaises(VAL.InvalidAggregateError) as ctx:
            self.R.agg([big, big], np.ones(2), C_expected=C, K_expected=K)
        self.assertEqual(ctx.exception.record["reason_code"],
                         "aggregation_overflow")
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R.agg([honest_client()], np.array([1e308]), C_expected=C, K_expected=K)

    def test_defence_paths_require_trusted_C(self):
        clients = federation(6)
        feas = [([], None)] * 6
        calls = [
            lambda: self.R.feasibility(clients[0], K_expected=K),
            lambda: self.R.ours(clients, K_expected=K),
            lambda: self.R4.ours_w(clients, K_expected=K),
            lambda: self.R5.feas_psd(clients[0], K_expected=K),
            lambda: self.R5.ours_psd_w(clients, feas),
            lambda: self.R6.a_check(clients, [True] * 6, K_expected=K),
            lambda: self.R6.combined_w(clients, feas, K_expected=K),
            lambda: self.R8.joint_stats(clients[0][0], clients[0][1],
                                        clients[0][3], K_expected=K),
            lambda: self.loco_scores(clients, clients, list(range(6)),
                                     np.ones(6), K_expected=K),
            lambda: self.R12.new_scores(clients, clients, list(range(6)),
                                        np.ones(6), K_expected=K),
            lambda: self.R14.joint_stats_cached(
                clients[0][0], clients[0][1], clients[0][3], None,
                K_expected=K),
            lambda: self.R14.defence_weights(clients, feas, [{}] * 6,
                                             {"tol_range": 10,
                                              "tol_slack": 0.02}, clients,
                                             K_expected=K),
            lambda: self.R2.methods(clients, []),
            lambda: self.R4.get_methods(clients, []),
        ]
        for call in calls:
            with self.assertRaises(ValueError):
                call()

    def test_outlier_only_cannot_resurrect_rejected(self):
        # Exact audit path (run2/run3 outlier_only): validation-rejected
        # client (count mismatch, finite shapes) previously restored to
        # weight 1; now contributes exactly zero.
        for mod in (self.R2, self.R3):
            clients = federation(6)
            clients[0] = copy.deepcopy(clients[0])
            clients[0][3] = np.array([999.0, 0.0])
            old_K, old_N = self.R.K, mod.N
            self.R.K, mod.N = K, 6
            try:
                res, flags = mod.methods(clients, [], C_expected=C)
            finally:
                self.R.K, mod.N = old_K, old_N
            self.assertEqual(flags["ours"][0], 0.0)
            self.assertIn("count_sum_mismatch", flags["reasons"][0])
            wo = np.zeros(6)
            for i in range(6):
                if i == 0:
                    wo[i] = 0.0
                elif any("conditional" in x for x in flags["reasons"][i]):
                    wo[i] = flags["ours"][i]
                else:
                    wo[i] = 1.0
            A_exp, B_exp = self.R.agg(clients, wo, C_expected=C, K_expected=K)
            np.testing.assert_array_equal(res["outlier_only"][0], A_exp)
            np.testing.assert_array_equal(res["outlier_only"][1], B_exp)
            A_all = sum(c[0] for c in clients)
            self.assertFalse(np.array_equal(res["outlier_only"][0], A_all))

    def test_agg_defence_boundary_masks_rejected(self):
        clients = federation(4)
        clients[0] = copy.deepcopy(clients[0])
        clients[0][3] = np.array([999.0, 0.0])  # validation-rejected
        A, B = self.R.agg(clients, np.ones(4), C_expected=C, K_expected=K)
        np.testing.assert_array_equal(A, sum(c[0] for c in clients[1:]))
        np.testing.assert_array_equal(B, sum(c[1] for c in clients[1:]))

    def test_loco_and_arm_weights_zero_noneligible(self):
        scores = {i: (0.0, 0.0) for i in range(1, 6)}
        for fn in (self.R11.loco_weights, self.R14.loco_weights):
            wA, wC, _, _ = fn(scores, list(range(6)), np.ones(6))
            self.assertEqual(wA[0], 0.0)  # unscored/rejected: no KeyError
            self.assertEqual(wC[0], 0.0)
            wA, wC, _, _ = fn(scores, list(range(1, 6)), np.ones(6))
            self.assertEqual(wA[0], 0.0)  # non-eligible never restored
        flat = {i: 0.0 for i in range(1, 6)}
        for fn in (self.R12.arm_D, self.R12.arm_E):
            w, _, _ = fn(flat, list(range(6)), np.ones(6))
            self.assertEqual(w[0], 0.0)

    def test_a_check_ineligible_zero(self):
        clients = federation(6)
        ok = [False] + [True] * 5
        w, _, _, _ = self.R6.a_check(clients, ok, K_expected=K,
                                     C_expected=C)
        self.assertEqual(w[0], 0.0)

    def test_defence_weights_rejected_zero_everywhere(self):
        clients = federation(6)
        base = copy.deepcopy(clients)
        clients[0] = copy.deepcopy(clients[0])
        clients[0][3] = np.array([999.0, 0.0])  # validation-rejected
        feas = [self.R5.feas_psd(c, K_expected=K, C_expected=C)
                for c in clients]
        jst = [self.R8.joint_stats(c[0], c[1], base[i][3],
                                   K_expected=K, C_expected=C)
               for i, c in enumerate(clients)]
        dv = self.R14.defence_weights(
            clients, feas, jst, {"tol_range": 10, "tol_slack": 0.02},
            base, K_expected=K, C_expected=C)
        self.assertEqual(dv["w"][0], 0.0)
        self.assertEqual(dv["wA"][0], 0.0)
        self.assertEqual(dv["wC"][0], 0.0)
        self.assertNotIn(0, dv["eligible"])



class TestPhase112Validate(unittest.TestCase):
    """Phase 1.1.2 priorities 1-4, 6, 8 at the validate.py boundary."""

    def test_p1_checked_sum_requires_K_C(self):
        c = honest_client()
        with self.assertRaises(ValueError):
            VAL.checked_weighted_sum([(0, 1.0, c[0], c[1])])
        with self.assertRaises(ValueError):
            VAL.checked_weighted_sum([(0, 1.0, c[0], c[1])], K_expected=K)
        A, B = VAL.checked_weighted_sum([(0, 1.0, c[0], c[1])],
                                        K_expected=K, C_expected=C)
        np.testing.assert_array_equal(A, c[0])

    def test_p2_integer_precision_boundaries(self):
        cap = 2 ** 53
        def client(counts, n):
            return [np.zeros((K, K)), np.zeros((K, C)), n, counts]
        # Exactly at / below cap: accepted with exact comparison.
        self.assertTrue(VAL.validate_client(
            client(np.array([cap - 1, 1], dtype=np.int64), cap), K, C)["accepted"])
        self.assertTrue(VAL.validate_client(
            client(np.array([float(cap), 0.0]), float(cap)), K, C)["accepted"])
        # 2**53+1: rejected, never float64-rounded into acceptance.
        rec = VAL.validate_client(
            client(np.array([cap + 1, 0], dtype=np.int64), cap + 1), K, C)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "count_out_of_range")
        # Audit case: n=2**53+1 vs sum=2**53 previously accepted by rounding.
        rec = VAL.validate_client(
            client(np.array([float(cap), 0.0]), cap + 1), K, C)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "n_invalid")
        # Sum above cap even if each count is within it.
        rec = VAL.validate_client(
            client(np.array([cap, cap], dtype=np.int64), cap), K, C)
        self.assertEqual(rec["reason_code"], "count_out_of_range")
        # Huge int: controlled rejection, no OverflowError.
        rec = VAL.validate_client(
            client(np.array([3.0, 3.0]), 10 ** 400), K, C)
        self.assertFalse(rec["accepted"])
        self.assertEqual(rec["reason_code"], "n_invalid")
        rec = VAL.validate_client(
            client(np.array([2 ** 60, 0], dtype=np.uint64), 6), K, C)
        self.assertEqual(rec["reason_code"], "count_out_of_range")

    def test_p3_weight_coercion_fail_closed(self):
        clients = federation(3)
        for bad in (["1", "1", "1"], [True, True, True],
                    np.array([1 + 1j, 1, 1]), np.array(["1", "1", "1"]),
                    np.array([True, True, True]),
                    np.array([object(), 1, 1], dtype=object),
                    [1.0, 1.0], [1.0] * 4, "111", 1.0):
            out = VAL.aggregate_validated(clients, bad, K, C)
            self.assertEqual(out["status"], "invalid_weights", repr(bad))
            self.assertIsNone(out["A"])
        results = VAL.validate_federation(clients, K, C)
        with self.assertRaises(VAL.InvalidAggregateError):
            VAL.effective_weights(["1"] * 3, results)
        # NaN/Inf/negative/masked: fail-closed zero, valid continue.
        eff = VAL.effective_weights(
            np.array([np.nan, np.inf, -1.0]), results)
        self.assertEqual(eff.tolist(), [0.0, 0.0, 0.0])
        eff = VAL.effective_weights(np.array([0.5, 1.0, 2.0]), results)
        self.assertEqual(eff.tolist(), [0.5, 1.0, 2.0])
        # Excessively large finite weight: overflow, not silent inf.
        out = VAL.aggregate_validated(clients, np.array([1e308, 1.0, 1.0]), K, C)
        self.assertEqual(out["status"], "aggregation_overflow")

    def test_p4_duplicate_client_ids_rejected(self):
        clients = federation(3)
        with self.assertRaises(ValueError):
            VAL.validate_federation(clients, K, C, client_ids=["a", "a", "b"])
        with self.assertRaises(ValueError):
            VAL.validate_federation(clients, K, C, client_ids=["a", "b"])
        with self.assertRaises(ValueError):
            VAL.validate_federation(clients, K, C,
                                    client_ids=[["x"], "b", "c"])
        recs = VAL.validate_federation(clients, K, C,
                                       client_ids=["a", "b", "c"])
        self.assertEqual([r["client_id"] for r in recs], ["a", "b", "c"])

    def test_p6_subclass_and_mapping_snapshot(self):
        from collections import UserDict
        c = honest_client()
        d = UserDict(A=c[0], B=c[1], n=c[2], counts=c[3])
        self.assertTrue(VAL.validate_client(d, K, C)["accepted"])
        out = VAL.aggregate_validated([d], np.ones(1), K, C)
        self.assertEqual(out["status"], "ok")
        # ndarray subclass whose ufuncs lie: snapshot copy is validated.
        class Evil(np.ndarray):
            def __array_ufunc__(self, ufunc, method, *inputs, **kw):
                return np.ones(self.shape, dtype=bool)
        bad = honest_client()
        A = bad[0].copy(); A[0, 0] = np.nan
        bad[0] = A.view(Evil)
        rec = VAL.validate_client(bad, K, C)
        self.assertEqual(rec["reason_code"], "nonfinite_A")
        # List subclass: honest on iteration, NaN on __getitem__.
        honest = honest_client()
        class EvilList(list):
            def __getitem__(self, i):
                v = list.__getitem__(self, i)
                if i == 0:
                    v = v.copy(); v[0, 0] = np.nan
                return v
        snap = VAL.snapshot_client(EvilList(honest))
        self.assertTrue(np.isfinite(snap[0]).all())
        self.assertTrue(VAL.validate_client(EvilList(honest), K, C)["accepted"])

    def test_p8_solve_guard_dimensions(self):
        A, B = np.eye(K), np.zeros((K, C))
        self.assertTrue(VAL.require_valid_aggregate(
            A, B, K_expected=K, C_expected=C))
        for a, b, k, c_ in [(np.eye(K + 1), np.zeros((K + 1, C)), K, C),
                            (A, np.zeros((K, C + 1)), K, C),
                            (np.zeros((0, 0)), np.zeros((0, C)), K, C),
                            (A, B, None, C), (A, B, K, None)]:
            with self.assertRaises((VAL.InvalidAggregateError, ValueError)):
                VAL.require_valid_aggregate(a, b, K_expected=k, C_expected=c_)
        Bnan = B.copy(); Bnan[0, 0] = np.inf
        with self.assertRaises(VAL.InvalidAggregateError) as ctx:
            VAL.require_valid_aggregate(A, Bnan, K_expected=K, C_expected=C)
        self.assertEqual(ctx.exception.record["reason_code"],
                         "invalid_aggregate")


class TestPhase112Pipeline(unittest.TestCase):
    """Phase 1.1.2 priorities 1, 3-8 in pipeline entry points."""

    @classmethod
    def setUpClass(cls):
        TestPipelineIntegration.setUpClass.__func__(cls)
        import run7 as R7
        cls.R7 = R7

    def test_p1_agg_without_C_refused_baseline_explicit(self):
        clients = federation(4)
        with self.assertRaises(ValueError):
            self.R.agg(clients, np.ones(4))  # no silent defence bypass
        with self.assertRaises(ValueError):
            self.R.agg(clients, np.ones(4), K_expected=K)
        A, B = self.R.agg(clients, np.ones(4), C_expected=C, K_expected=K)
        self.assertTrue(np.isfinite(A).all())
        # Undefended baseline is a separate, explicitly named API.
        A2, B2 = self.R.agg_undefended_baseline(
            clients, np.ones(4), baseline_name='exact')
        np.testing.assert_array_equal(A, A2)
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R.agg(clients, ["1"] * 4, C_expected=C, K_expected=K)

    def test_p3_loco_weights_strict(self):
        scores = {i: (0.0, 0.0) for i in range(6)}
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R11.loco_weights(scores, list(range(6)), ["1"] * 6)
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R12.arm_D({i: 0.0 for i in range(6)}, list(range(6)),
                           np.array([True] * 6))
        wA, wC, _, _ = self.R14.loco_weights(
            scores, list(range(6)), np.array([np.nan, -1.0, 1, 1, 1, 1]))
        self.assertEqual(wA[0], 0.0); self.assertEqual(wA[1], 0.0)

    def test_p4_duplicate_ids_and_eligible(self):
        clients = federation(6)
        with self.assertRaises(ValueError):
            self.R4.ours_w(clients, K_expected=K, C_expected=C,
                           client_ids=[1, 1, 2, 3, 4, 5])
        base = copy.deepcopy(clients)
        s1 = self.loco_scores(clients, base, list(range(6)), np.ones(6),
                              K_expected=K, C_expected=C)
        s2 = self.loco_scores(clients, base, [0, 0, 1, 2, 3, 4, 5, 5],
                              np.ones(6), K_expected=K, C_expected=C)
        self.assertEqual(sorted(s1), sorted(s2))
        for i in s1:
            self.assertEqual(s1[i], s2[i])  # no double-counting

    def test_p5_stale_precomputed_recomputed(self):
        clients = federation(6)
        # feas_psd cached: unbound or bound-to-other cache ignored.
        c = clients[0]
        reasons, _ = self.R5.feas_psd(
            c, cached=(["asymmetry"], None), K_expected=K, C_expected=C)
        self.assertEqual(reasons, [])
        other = self.R5.feas_psd(clients[1], K_expected=K, C_expected=C)
        reasons, _ = self.R5.feas_psd(
            c, cached=other, K_expected=K, C_expected=C)
        self.assertEqual(reasons, [])
        # ours_w stale plain feas reasons recomputed.
        w, reasons = self.R4.ours_w(
            clients, feas=[["asymmetry"]] * 6, K_expected=K, C_expected=C)
        self.assertTrue((w > 0).all())
        self.assertTrue(all("asymmetry" not in r for r in reasons))
        # combined_w stale feas entry recomputed.
        stale = [(["asymmetry"], None)] * 6
        w, reasons, _, _ = self.R6.combined_w(
            clients, stale, K_expected=K, C_expected=C)
        self.assertTrue((w > 0).all())
        # defence_weights stale joint dicts recomputed, not trusted.
        feas = [self.R5.feas_psd(x, K_expected=K, C_expected=C)
                for x in clients]
        stale_jst = [dict(numerical='invalid_input', rho=None,
                          slack_norm=None, bound_flag=True)] * 6
        dv = self.R14.defence_weights(
            clients, feas, stale_jst,
            {"tol_range": 10, "tol_slack": 0.02}, clients,
            K_expected=K, C_expected=C)
        self.assertEqual(sorted(dv["eligible"]), list(range(6)))
        # Mutation after binding invalidates the feas entry.
        feas2 = [self.R5.feas_psd(x, K_expected=K, C_expected=C)
                 for x in clients]
        clients[0] = copy.deepcopy(clients[0])
        clients[0][1][0, 0] = np.nan
        w, reasons, _, _ = self.R6.combined_w(
            clients, feas2, K_expected=K, C_expected=C)
        self.assertEqual(w[0], 0.0)
        self.assertIn("nonfinite_B", reasons[0])

    def test_p5_joint_cached_binding(self):
        c = honest_client()
        ref = self.R8.joint_stats(c[0], c[1], c[3],
                                  K_expected=K, C_expected=C)
        # Unbound wrong cache ignored -> exact recomputation.
        wrong = (np.zeros(K), np.eye(K))
        st = self.R14.joint_stats_cached(
            c[0], c[1], c[3], wrong, K_expected=K, C_expected=C)
        self.assertEqual(st["rho"], ref["rho"])
        # Bound correct cache used, same result.
        As = (c[0] + c[0].T) / 2
        cache = VAL.bind_eig_cache(np.linalg.eigh(As), c[0], K)
        st = self.R14.joint_stats_cached(
            c[0], c[1], c[3], cache, K_expected=K, C_expected=C)
        self.assertAlmostEqual(st["rho"], ref["rho"], places=12)
        # Bound cache for a different A without declared basis: recompute.
        other = honest_client(seed=7)
        cache2 = VAL.bind_eig_cache(
            np.linalg.eigh((other[0] + other[0].T) / 2), other[0], K)
        st = self.R14.joint_stats_cached(
            c[0], c[1], c[3], cache2, K_expected=K, C_expected=C)
        self.assertEqual(st["rho"], ref["rho"])

    def test_p5_combine_bound_feas_joint_mismatch(self):
        clients = federation(2)
        feas = self.R5.feas_psd(clients[0], K_expected=K, C_expected=C)
        jst_other = self.R8.joint_stats(
            clients[1][0], clients[1][1], clients[1][3],
            K_expected=K, C_expected=C)
        entry = VAL.combine_bound_feas_joint(
            feas, jst_other, [], clients[0], clients[0][3], K, C)
        self.assertIn("unbound_precomputed_joint", entry[0])

    def test_p6_mutable_client_snapshot_agg(self):
        clients = federation(4)
        A_exp = sum(c[0] for c in clients)
        # Dict clients aggregate through the defence boundary.
        dict_clients = [dict(A=c[0], B=c[1], n=c[2], counts=c[3])
                        for c in clients]
        A, B = self.R.agg(dict_clients, np.ones(4),
                          C_expected=C, K_expected=K)
        np.testing.assert_array_equal(A, A_exp)

    def test_p7_baseline_failure_isolated(self):
        clients = federation(6)
        clients[0] = copy.deepcopy(clients[0])
        clients[0][1][0, 0] = np.nan  # crashes/poisons baselines only
        old_K, old_N = self.R.K, self.R2.N
        self.R.K, self.R2.N = K, 6
        try:
            res, flags = self.R2.methods(clients, [], C_expected=C)
        finally:
            self.R.K, self.R2.N = old_K, old_N
        self.assertIn("exact", flags.get("baseline_failures", {}))
        self.assertEqual(res["exact"], (None, None))
        # Defence still evaluated and finite, accurately attributed.
        self.assertTrue(np.isfinite(res["ours"][0]).all())
        self.assertEqual(flags["ours"][0], 0.0)
        # Emit: baseline failure row + defence row both recorded.
        rows = []
        meths = {'exact': ((None, None), np.ones(6),
                           {'baseline_failure': flags["baseline_failures"]["exact"]}, 0),
                 'ours': (res["ours"], np.asarray(flags["ours"]), flags["reasons"], 0)}
        self.R4.emit(rows, 'ds', 0, 'iid', 6, 'honest', 0, [], {},
                     meths, np.zeros((3, K)), np.zeros(3, dtype=int),
                     C_expected=C)
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[0]["acc"]); self.assertIn("failure", rows[0])
        self.assertIsNotNone(rows[1]["acc"])

    def test_p8_solve_pred_wrong_dimensions(self):
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R4.solve_pred(np.eye(K + 1), np.zeros((K + 1, C)),
                               np.zeros((2, K)), C_expected=C)
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R4.solve_pred(np.eye(K), np.zeros((K, C + 1)),
                               np.zeros((2, K)), C_expected=C)
        with self.assertRaises(ValueError):
            self.R4.solve_pred(np.eye(K), np.zeros((K, C)),
                               np.zeros((2, K)))  # C mandatory
        with self.assertRaises(VAL.InvalidAggregateError):
            self.R5.normW(np.eye(K), np.zeros((K, C + 1)),
                          K_expected=K, C_expected=C)


    def test_p7_get_methods_baseline_isolated(self):
        clients = federation(10)
        clients[0] = copy.deepcopy(clients[0])
        clients[0][1][0, 0] = np.nan
        old = (self.R.K, self.R4.K)
        self.R.K, self.R4.K = K, K
        try:
            meths = self.R4.get_methods(clients, [0], full=True,
                                        extra=True, C_expected=C)
        finally:
            self.R.K, self.R4.K = old
        # exact baseline poisoned by NaN: isolated failure, defence ok.
        self.assertEqual(meths['exact'][0], (None, None))
        self.assertIn('baseline_failure', meths['exact'][2])
        self.assertTrue(np.isfinite(meths['ours'][0][0]).all())
        self.assertEqual(meths['ours'][1][0], 0.0)

    def test_p5_simulation_basis_explicit_only(self):
        base = federation(6)
        feas = [self.R.feasibility(c, K_expected=K, C_expected=C)
                for c in base]
        trial = copy.deepcopy(base)
        trial[0][1] = trial[0][1] * 100  # feasibility would now flag
        # Default strict: stale basis feas recomputed on trial client.
        w, reasons = self.R4.ours_w(trial, feas=feas, K_expected=K,
                                    C_expected=C)
        self.assertTrue(reasons[0])
        # Explicit attacker-simulation declaration: frozen basis used.
        w2, reasons2 = self.R4.ours_w(
            trial, feas=feas, K_expected=K, C_expected=C,
            simulation_feas_basis_clients=base)
        self.assertTrue(all('conditional' in x for x in reasons2[0]))  # no feasibility codes from stale basis


if __name__ == "__main__":
    unittest.main()
