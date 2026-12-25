#!/usr/bin/env python3
"""Programmatic lint, citation, layout, and numeric cross-check for FCDS Option A."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
PUB = ROOT / "chapters/05_conclusion_future_work/alternative_paper/manuscript"
TEX = PUB / "main_fcds.tex"
PDF = PUB / "main_fcds.pdf"
LOG = PUB / "main_fcds.log"
DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots"

BANNED = [
    r"\bV5\b", r"\bV6\b", r"\bV7\b", r"\bV8\b", r"\bV9\b",
    r"\blookahead\b", r"\bHolm-8\b", r"\bLOZO\b", r"\bOpLoss-DRO\b",
    r"\bWP-A3\b", r"feasible_lower_bound", r"OpLoss-b0", r"\bG0\b", r"\bG4\b", r"\bG5\b",
    r"exact algebraic decomposition", r"zero-shot",
    r"Delta of this study", r"verified prior art", r"TU-preservation guard",
    r"synchronized causal cutoff", r"apples-to-apples", r"Fair Solver Protocol",
    r"Fair Hybrid Exact", r"\bstrawman\b", r"virtually eliminates", r"\bdramatically\b",
    r"Crucially,", r"Notably,", r"Importantly,", r"dominates by a wide margin",
    r"slashes shortfall",
]


def main() -> None:
    tex = TEX.read_text(encoding="utf-8")
    log = LOG.read_text(encoding="utf-8", errors="ignore")
    checks: list[tuple[str, bool, str]] = []

    # 1. Abstract word count & zero \cite
    m_abs = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    assert m_abs is not None, "Abstract not found"
    abs_txt = m_abs.group(1)
    clean_abs = re.sub(r"\$[^$]+\$", "MATH", abs_txt)
    clean_abs = re.sub(r"\\[a-zA-Z]+\*?", "", clean_abs)
    words = [w for w in re.split(r"\s+", clean_abs) if re.search(r"[A-Za-z0-9]", w)]
    checks.append(("abstract_no_cite", "\\cite" not in abs_txt, f"cites={'\\cite' in abs_txt}"))
    checks.append(("abstract_len_85_135", 85 <= len(words) <= 135, f"words={len(words)}"))

    # 2. Zero banned jargon / overclaims (outside comments)
    no_comm = "\n".join(ln for ln in tex.splitlines() if not ln.lstrip().startswith("%"))
    hits = [pat for pat in BANNED if re.search(pat, no_comm, re.I)]
    checks.append(("zero_banned_jargon", len(hits) == 0, f"hits={hits}"))

    # 3. Every includegraphics wrapped in Description + EndAccSupp
    n_inc = len(re.findall(r"\\includegraphics", no_comm))
    n_desc = len(re.findall(r"\\Description\{", no_comm))
    n_end = len(re.findall(r"\\EndAccSupp\{\}", no_comm))
    checks.append(("all_figs_alt_text", n_inc == n_desc == n_end and n_inc == 3, f"inc={n_inc}, desc={n_desc}, end={n_end}"))

    # 4. Zero literal markdown backticks (ignore LaTeX grave accents and `` opening quotes)
    no_grave = re.sub(r"\\`\{(?:\{\\[~'^`\"][A-Za-z]\}|\\[~'^`\"]\{[A-Za-z]\}|[A-Za-z])\}", "", no_comm)
    no_grave = no_grave.replace("``", "")
    checks.append(("zero_backticks", "`" not in no_grave, f"found={no_grave.count('`')}"))

    # 5. Author-supply markers preserved (never fabricated)
    markers = re.findall(r"\[\[AUTHOR-SUPPLY:[^\]]+\]\]", no_comm)
    checks.append(("author_markers_preserved", len(markers) >= 3, f"count={len(markers)}"))

    # 6. Log checks
    overfull = re.findall(r"Overfull \\hbox.*", log)
    undef = re.findall(r"(?:Citation .* undefined|Reference .* undefined)", log)
    missing = re.findall(r"Missing character:.*", log)
    errs = re.findall(r"^! .*", log, re.M)
    checks.append(("zero_overfull_hbox", len(overfull) == 0, f"count={len(overfull)} {overfull[:3]}"))
    checks.append(("zero_undef_ref_cite", len(undef) == 0, f"count={len(undef)} {undef[:3]}"))
    checks.append(("zero_missing_char", len(missing) == 0, f"count={len(missing)} {missing[:3]}"))
    checks.append(("zero_latex_errors", len(errs) == 0, f"count={len(errs)}"))

    # 7. Page count <= 28
    info = subprocess.check_output(["pdfinfo", str(PDF)], text=True)
    m_pg = re.search(r"Pages:\s+(\d+)", info)
    pages = int(m_pg.group(1)) if m_pg else -1
    checks.append(("pages_le_28", 1 <= pages <= 28, f"pages={pages}"))

    # 8. Structural & content assertions for Option A
    checks.append(("flow_exact_eq1", "a_{t,z} \\le x_{t,z}" in no_comm and "a_{t,z}+r_{t,z}\\le 1" not in no_comm, "checked"))
    checks.append(("accounting_identity", "accounting identity" in no_comm, "checked"))
    checks.append(("temporal_holdout_2026", "temporal holdout" in no_comm or "out-of-time 2026" in no_comm, "checked"))
    checks.append(("no_sec63_dro", "\\subsection{Discussion: Diagonal Regularization" not in no_comm, "checked"))
    checks.append(("no_paradox_claim", "paradox" not in no_comm.lower().replace("fig2_c2_two_force_paradox", ""), "checked"))
    checks.append(("no_hub_hold_collision", not re.search(r"columns \$\(h_1, a_\{1,1\}", no_comm), "checked"))
    checks.append(("sx_def_complete", "denote total daily swaps" in no_comm, "checked"))
    checks.append(("holm_control_present", "Holm--Bonferroni" in no_comm and "p_{\\mathrm{Holm}}" in no_comm, "checked"))
    checks.append(("holzhauser_order_ok", "Holzhauser2016,Holzhauser2017ejor,Holzhauser2017ipl" in no_comm, "checked"))
    checks.append(("thm3_grammar_ok", "schedules" not in no_comm or "schedules attains" not in no_comm, "checked"))
    pdf_txt = subprocess.check_output(["pdftotext", str(PDF), "-"], text=True)
    checks.append(("pdf_sx_def_present", "denote total daily swaps" in " ".join(pdf_txt.split()), "checked"))

    # 9. Exact numeric cross-checks against all CSV/JSON artifacts
    e1 = json.loads((DATA / "exp1_frontier_scaling/exp1_frontier_summary.json").read_text())
    hyb = json.loads((DATA / "exp1_frontier_scaling/exp1_fair_hybrid_summary.json").read_text())
    b1 = json.loads((DATA / "theory_b_verification/b1_exact_matching_audit.json").read_text())
    b2 = json.loads((DATA / "theory_b_verification/b2_subdeterminants_audit.json").read_text())
    b3 = json.loads((DATA / "theory_b_verification/b3_tightness_audit.json").read_text())
    e2_sf_base = pd.read_csv(DATA / "exp2_shadow_prices/exp2_shortfall_summary.csv")
    e2_cal_base = pd.read_csv(DATA / "exp2_shadow_prices/exp2_shadow_calibration.csv")
    e2_sf_up = pd.read_csv(DATA / "exp2_shadow_prices/exp2_upgrades_shortfall.csv")
    e2_cal_up = pd.read_csv(DATA / "exp2_shadow_prices/exp2_upgrades_calibration.csv")
    e3_c_up = pd.read_csv(DATA / "exp3_regularized_matrix/exp3_upgrades_contrasts_mbb7.csv")
    e3_ld = pd.read_csv(DATA / "exp3_regularized_matrix/exp3_upgrades_london_mpc.csv")

    checks.append(
        (
            "b1_b2_b3_audits_ok",
            b1["match_rate"] == 1.0 and b2["bimodular_iff_m_eq_2"] and all(r["exact_tight"] for r in b3["part_b3a_tightness_under_A1"]),
            f"B1={b1['n_exact_matches']}/{b1['n_budgets_checked']}, B2=m=2..24, B3={len(b3['part_b3a_tightness_under_A1'])}",
        )
    )

    expected_strings = [
        # Exp 1 flow-exact Hybrid Exact (fresh uncontended serial)
        f"{hyb['datasets']['NYC_HVFHV_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['NYC_HVFHV_2025']['full_milp_s_median']:.3f}",
        f"{hyb['datasets']['NYC_HVFHV_2025']['speedup_hyb_vs_full_median']:.2f}",
        f"{hyb['datasets']['NYC_Yellow_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['NYC_Yellow_2025']['speedup_hyb_vs_full_median']:.2f}",
        f"{hyb['datasets']['London_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['London_2025']['speedup_hyb_vs_full_median']:.2f}",
        f"{hyb['datasets']['ChainedB5_m46']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['ChainedB5_m46']['speedup_alg1_vs_full_median']:.2f}",
        f"{e1['real_panels']['London_2025']['gap_zero_pct']:.2f}",
        # Exp 2 ML & London upgrades
        f"{e2_sf_up[(e2_sf_up.service=='HVFHV')&(e2_sf_up.forecaster=='ml_hgbt_lag1')]['WAPE_pct'].iloc[0]:.2f}",
        f"{e2_sf_up[(e2_sf_up.service=='Yellow')&(e2_sf_up.forecaster=='ml_hgbt_lag1')]['WAPE_pct'].iloc[0]:.2f}",
        f"{e2_sf_up[(e2_sf_up.service=='HVFHV')&(e2_sf_up.forecaster=='ml_hgbt_lag14')&(e2_sf_up.B1==15)]['shortfall_pred_minus_real'].iloc[0]:.1f}",
        f"{e2_sf_up[(e2_sf_up.service=='HVFHV')&(e2_sf_up.forecaster=='ml_hgbt_lag14')&(e2_sf_up.B1==25)]['real_pool'].iloc[0]:.1f}",
        f"{e2_sf_up[(e2_sf_up.service=='HVFHV')&(e2_sf_up.forecaster=='ml_hgbt_lag1')&(e2_sf_up.B1==25)]['real_pool'].iloc[0]:.1f}",
        f"{e2_sf_up[(e2_sf_up.service=='London')&(e2_sf_up.forecaster=='lag14')&(e2_sf_up.B1==15)]['shortfall_pred_minus_real'].iloc[0]:.1f}",
        f"{e2_sf_up[(e2_sf_up.service=='London')&(e2_sf_up.forecaster=='raw_lag14')&(e2_sf_up.B1==15)]['shortfall_pred_minus_real'].iloc[0]:.1f}",
        f"{e2_cal_up[(e2_cal_up.service=='London')&(e2_cal_up.forecaster=='raw_lag14')&(e2_cal_up.B==25)]['ratio_pred_over_oracle'].iloc[0]:.3f}",
        f"{e2_cal_up[(e2_cal_up.service=='London')&(e2_cal_up.forecaster=='raw_lag14')&(e2_cal_up.B==40)]['ratio_pred_over_oracle'].iloc[0]:.3f}",
        # Exp 3 MPC & ML 0/56 checks
        f"{e3_c_up[(e3_c_up.split=='Q3_2025')&(e3_c_up.forecaster=='same_dow_lag14')&(e3_c_up.service=='HVFHV')&(e3_c_up.contrast=='Joint_Plugin - MPC_H6')]['diff_per_hr'].max():.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2025')&(e3_c_up.forecaster=='same_dow_lag14')&(e3_c_up.service=='Yellow')&(e3_c_up.contrast=='Joint_Plugin - MPC_H6')]['diff_per_hr'].max():.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2025')&(e3_c_up.forecaster=='ml_hgbt_lag14')&(e3_c_up.service=='HVFHV')&(e3_c_up.contrast=='Joint_Plugin - MPC_H6')]['diff_per_hr'].max():.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2025')&(e3_c_up.forecaster=='ml_hgbt_lag14')&(e3_c_up.service=='Yellow')&(e3_c_up.contrast=='Joint_Plugin - MPC_H6')]['diff_per_hr'].max():.2f}",
        f"{e3_c_up[(e3_c_up.service=='London')&(e3_c_up.contrast=='Joint_Plugin - MPC_H6')]['diff_per_hr'].max():.2f}",
        f"{e3_ld[(e3_ld.kappa==80.9)&(e3_ld.policy=='Joint_Plugin')]['mean_v_net_per_hr'].iloc[0]:.2f}",
        # Table 5 base rows reconciled against raw daily/summary CSVs
        f"{e2_sf_base[(e2_sf_base.service=='Yellow')&(e2_sf_base.forecaster=='lag14')&(e2_sf_base.B1==15)]['shortfall_pred_minus_real'].iloc[0]:.1f}",
        f"{e2_sf_base[(e2_sf_base.service=='Yellow')&(e2_sf_base.forecaster=='lag14')&(e2_sf_base.B1==15)]['realization_ratio'].iloc[0]:.3f}",
        f"{e2_cal_base[(e2_cal_base.service=='HVFHV')&(e2_cal_base.forecaster=='lag1')&(e2_cal_base.B==25)]['ratio_pred_over_oracle'].iloc[0]:.3f}",
        # Table 7 Panel A reconciled Jnt - H1 cells
        f"{e3_c_up[(e3_c_up.split=='Q3_2025')&(e3_c_up.forecaster=='ml_hgbt_lag1')&(e3_c_up.service=='Yellow')&(e3_c_up.kappa==1566.3)&(e3_c_up.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2026')&(e3_c_up.forecaster=='same_dow_lag14')&(e3_c_up.service=='HVFHV')&(e3_c_up.kappa==1147.4)&(e3_c_up.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2026')&(e3_c_up.forecaster=='same_dow_lag14')&(e3_c_up.service=='Yellow')&(e3_c_up.kappa==1662.8)&(e3_c_up.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2026')&(e3_c_up.forecaster=='ml_hgbt_lag14')&(e3_c_up.service=='HVFHV')&(e3_c_up.kappa==1108.8)&(e3_c_up.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c_up[(e3_c_up.split=='Q3_2026')&(e3_c_up.forecaster=='ml_hgbt_lag14')&(e3_c_up.service=='Yellow')&(e3_c_up.kappa==1804.1)&(e3_c_up.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        "0/56",
        "-0.61",
        "2.68",
        "4.83",
        "2.92",
    ]
    missing_nums = [s for s in expected_strings if s not in no_comm]
    checks.append(("numeric_cross_check", len(missing_nums) == 0, f"matched={len(expected_strings)-len(missing_nums)}/{len(expected_strings)} missing={missing_nums}"))

    passed = 0
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:26s} | {detail}")
        if ok:
            passed += 1
    print(f"\nTOTAL: {passed}/{len(checks)} checks passed. Pages={pages}")
    print("AUTHOR-SUPPLY markers:")
    for mk in markers:
        print("  -", mk)
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
