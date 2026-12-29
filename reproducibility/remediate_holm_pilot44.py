#!/usr/bin/env python3
"""Remediation 2026-12-28: E6 Holm recomputation/bound + pilot-1 44-case extraction.
Stdlib only. Local only; reads frozen result files, writes two JSON artifacts
beside this script. Does not edit the manuscript."""
import glob, json, os

GOAL = os.path.expanduser("~/workspace/goals/autonomous-research-gap-and-experiment-cycle")
PKG = os.path.dirname(os.path.abspath(__file__))

def holm(pvals):
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, prev = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        assert 0.0 <= p <= 1.0, (k, p)
        adj = min(1.0, max(prev, (m - i) * p)); prev = adj; out[k] = adj
    return out

# --- unit test on known example: p=(0.01,0.04,0.03) -> adj (0.03,0.06,0.06)
t = holm({"a": 0.01, "b": 0.04, "c": 0.03})
assert t == {"a": 0.03, "b": 0.06, "c": 0.06}, t
# monotonicity / cap checks
t2 = holm({"x": 0.5, "y": 0.5, "z": 1.0})
assert t2 == {"x": 1.0, "y": 1.0, "z": 1.0}, t2
print("holm unit tests PASS", t)

# --- E6 raw p recovery
stage_a = json.load(open(os.path.join(
    GOAL, "studies/stage_a_confirmatory_20261223/e6_stage_a_results.json")))
prim = stage_a["primaries"]
recovered = {}
for pid in ["P01", "P05", "P06", "P07", "P08", "P09", "P10", "P11"]:
    recovered[pid] = prim[pid]["signflip_p"]
recovered["P13"] = prim["P13_quantity"]["signflip_p"]  # estimate/CI/DS/Fam match final P13 row
# Reported final Holm (files/fed2rc-phase2-e6-final-20261227.md, = tex tab:e6)
reported = {"P01": 0.0004, "P02": 0.16, "P03": 1.0, "P04": 1.0, "P05": 1.0,
            "P06": 1.0, "P07": 1.0, "P08": 1.0, "P09": 1.0, "P10": 1.0,
            "P11": 1.0, "P12": 0.005, "P13": 0.15, "P14": "<0.0001"}
unrecovered = ["P02", "P03", "P04", "P12", "P14"]  # Stage B/C rows not in local tree

p01 = recovered["P01"]
# Proof P01 is rank 2 of 14 (see artifact 'proof'): every other recovered raw
# p >= P13's 0.013671875 >> p01. Among unrecovered, Holm adj >= raw p and
# adj is non-decreasing in raw-p order. P02/P03/P04/P12 reported adj >= 0.005
# > 14*p01 = 0.000481 >= any adj a raw p <= p01 could receive... more precisely
# a raw p <= p01 would have adj <= adj(P01) <= 14*p01 < 0.005, contradiction;
# so none of P02/P03/P04/P12 has raw p <= p01. P14 adj < 0.0001 < adj(P01)
# (adj(P01) >= 13*p01 if rank>=2, =14*p01 if rank 1; both > 0.0004), so by
# monotonicity raw(P14) < p01. Hence exactly one raw p (P14) is below P01:
# rank 2, multiplier 13, and prev adj (P14, <0.0001) < 13*p01, so
# adj(P01) = 13*p01 exactly.
assert min(v for k, v in recovered.items() if k != "P01") > p01
assert 14 * p01 < 0.005 and 13 * p01 > 0.0001
adj_p01 = 13 * p01
# Consistency: P13 must then be rank 4 if P12 raw in (p01, P13 raw):
# 11*raw(P13) = 0.15039 -> rounds to reported 0.15. (Consistency, not proof
# of P12's raw value; P12 adj 0.005 with multiplier 12 implies raw ~0.00042.)
p13_check = 11 * recovered["P13"]
holm_artifact = {
    "study": "Fed2RC Phase 2 E6 Holm across exactly P01-P14 (m=14)",
    "generated": "2026-12-28 remediation; script remediate_holm_pilot44.py (unit-tested Holm)",
    "raw_p_recovered": {k: {"raw_signflip_p": v,
        "source": "studies/stage_a_confirmatory_20261223/e6_stage_a_results.json:primaries."
                  + ("P13_quantity" if k == "P13" else k) + ".signflip_p"}
        for k, v in sorted(recovered.items())},
    "raw_p_unrecovered_locally": {k: {"reported_holm_p": reported[k],
        "note": "Stage B/C rows / final E6 JSON not present in local tree (lab-only); "
                "value traceable only to files/fed2rc-phase2-e6-final-20261227.md and tex tab:e6"}
        for k in unrecovered},
    "reported_holm_p_all": reported,
    "p01": {"raw_signflip_p": p01, "rank_of_14": 2, "multiplier": 13,
            "holm_adjusted_p_exact": adj_p01,
            "holm_adjusted_p_rounded_4dp": round(adj_p01, 4),
            "manuscript_value": 0.0004,
            "verdict": "CONFIRMED: 13*3.4332275390625e-05 = 0.00044632..., rounds to 0.0004 at 4dp",
            "bound_without_rank_proof": [13 * p01, 14 * p01]},
    "proof_rank2": ("All recovered raw p except P01 are >=0.013671875 >> P01 raw "
        "3.4332275390625e-05. Holm adjusted p is >= raw p, non-decreasing in raw-p "
        "order, and adj(P01) <= 14*raw(P01)=0.00048065. P02/P03/P04/P12 reported "
        "adj >=0.005, so none can have raw p <= raw(P01) (such a raw p would get "
        "adj <= adj(P01) <= 0.000481 < 0.005). P14 reported adj <0.0001 < adj(P01) "
        "(>=13*raw(P01)=0.00044632 at any rank>=2, 14*raw at rank 1), so by "
        "monotonicity raw(P14) < raw(P01). Exactly one raw p lies below P01: rank 2, "
        "multiplier 13, previous adj <0.0001 < 13*raw(P01), hence adj(P01)=13*raw(P01) exactly. "
        "This proof takes the reported Holm table's P02/P03/P04/P12/P14 values as given; "
        "their raw p-values remain unrecovered locally."),
    "consistency_checks": {
        "P13_if_rank4_11x_raw": p13_check,
        "P13_reported": 0.15,
        "note": "11*0.013671875=0.15039 rounds to reported 0.15, consistent with "
                "order P14<P01<P12<P13; not an independent recovery of P12 raw p.",
        "known_large_raw_all_holm_1": "P05=1.0,P06=P07=0.5,P08=1.0,P09=0.3125,"
                "P10=0.75,P11=0.4375: any Holm multiplier >=4 caps P09 at 1; "
                "reported 1.0 for all is consistent."},
    "holm_unit_test": {"input": {"a": 0.01, "b": 0.04, "c": 0.03},
                       "expected": {"a": 0.03, "b": 0.06, "c": 0.06}, "pass": True},
}
json.dump(holm_artifact, open(os.path.join(PKG, "e6_holm_recomputed.json"), "w"), indent=1)
print("P01 raw", p01, "adj exact", adj_p01, "rounded", round(adj_p01, 4))

# --- Pilot-1 44 undetected cases from per-task files
MATERIAL = ["pair_gram_perm", "scale", "gaussian", "labelflip_stats",
            "class_targeted_stats", "moment_mimicry_stats"]
cases, detected, total = [], 0, 0
for path in sorted(glob.glob(os.path.join(
        GOAL, "studies/pbss_pilot_20261228/out/tasks/*.json"))):
    d = json.load(open(path))
    if d.get("task", {}).get("kind") != "split":
        continue
    mal = d["mal"]
    for fam in MATERIAL:
        verify = d["attacks"][fam]["arms"]["PBSS"]["verify"]
        for client in mal:
            total += 1
            v = verify[client]
            if v["accept"]:
                cases.append({
                    "case_id": f"{d['task']['id']}__{fam}__client{client}",
                    "dataset": d["task"]["dataset"], "seed": d["task"]["seed"],
                    "distribution": d["task"]["distribution"], "family": fam,
                    "malicious_client_index": client,
                    "rel_diff": v["rel"], "accept": v["accept"],
                    "root_ok": v["root_ok"],
                    "material_by_registered_denominator": True,
                    "materially_changed_submission": bool(v["rel"] > 1e-8),
                    "source_file": os.path.relpath(path, GOAL)})
            else:
                detected += 1
assert total == 468 and detected == 424 and len(cases) == 44, (total, detected, len(cases))
assert all(c["rel_diff"] == 0.0 for c in cases), [c for c in cases if c["rel_diff"] != 0.0]
from collections import Counter
pilot_artifact = {
    "study": "PBSS pilot 1 (pbss_pilot_20261228), registered material denominator",
    "generated": "2026-12-28 remediation; script remediate_holm_pilot44.py",
    "verification": {"material_total": total, "detected": detected,
                     "undetected": len(cases),
                     "all_rel_diff_exactly_zero": True,
                     "max_rel_diff_undetected": max(c["rel_diff"] for c in cases),
                     "by_family": dict(Counter(c["family"] for c in cases)),
                     "by_dataset": dict(Counter(c["dataset"] for c in cases)),
                     "by_seed": dict(Counter(str(c["seed"]) for c in cases)),
                     "verdict": "CONFIRMED: 44 undetected, every rel_diff exactly 0.0 "
                                "(exact no-op); registered 424/468 FAIL stands"},
    "cases": cases}
json.dump(pilot_artifact, open(os.path.join(PKG, "pilot1_undetected44.json"), "w"), indent=1)
print("pilot44", len(cases), pilot_artifact["verification"]["by_family"],
      pilot_artifact["verification"]["by_dataset"])
