#!/usr/bin/env python3
"""Programmatic lint, citation, layout, and numeric cross-check for FCDS V9.5."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
PUB = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_fcds_v9"
TEX = PUB / "main_fcds_v9.tex"
PDF = PUB / "main_fcds_v9.pdf"
LOG = PUB / "main_fcds_v9.log"
DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots/v9"

BANNED = [
    r"\bV5\b", r"\bV6\b", r"\bV7\b", r"\bV8\b", r"\bV9\b",
    r"\blookahead\b", r"\bHolm-8\b", r"\bLOZO\b", r"\bOpLoss-DRO\b",
    r"\bWP-A3\b", r"feasible_lower_bound", r"OpLoss-b0", r"\bG0\b", r"\bG4\b", r"\bG5\b",
]


def main() -> None:
    tex = TEX.read_text(encoding="utf-8")
    log = LOG.read_text(encoding="utf-8", errors="ignore")
    checks: list[tuple[str, bool, str]] = []

    # 1. Abstract word count & zero \cite
    m_abs = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    assert m_abs is not None, "Abstract not found"
    abs_txt = m_abs.group(1)
    # Count rough words after stripping LaTeX commands
    clean_abs = re.sub(r"\$[^$]+\$", "MATH", abs_txt)
    clean_abs = re.sub(r"\\[a-zA-Z]+\*?", "", clean_abs)
    words = [w for w in re.split(r"\s+", clean_abs) if re.search(r"[A-Za-z0-9]", w)]
    checks.append(("abstract_no_cite", "\\cite" not in abs_txt, f"cites={'\\cite' in abs_txt}"))
    checks.append(("abstract_len_85_135", 85 <= len(words) <= 135, f"words={len(words)}"))

    # 2. Zero banned internal jargon (outside comments)
    no_comm = "\n".join(ln for ln in tex.splitlines() if not ln.lstrip().startswith("%"))
    hits = [pat for pat in BANNED if re.search(pat, no_comm, re.I)]
    checks.append(("zero_banned_jargon", len(hits) == 0, f"hits={hits}"))

    # 3. Every includegraphics wrapped in Description + EndAccSupp
    n_inc = len(re.findall(r"\\includegraphics", no_comm))
    n_desc = len(re.findall(r"\\Description\{", no_comm))
    n_end = len(re.findall(r"\\EndAccSupp\{\}", no_comm))
    checks.append(("all_figs_alt_text", n_inc == n_desc == n_end and n_inc == 3, f"inc={n_inc}, desc={n_desc}, end={n_end}"))

    # 4. Zero literal markdown backticks (ignore LaTeX grave accents like \`{y} or \`{\^{o}})
    no_grave = re.sub(r"\\`\{(?:\{\\[~'^`\"][A-Za-z]\}|\\[~'^`\"]\{[A-Za-z]\}|[A-Za-z])\}", "", no_comm)
    checks.append(("zero_backticks", "`" not in no_grave, f"found={no_grave.count('`')}"))

    # 5. Author-supply markers present (never fabricated)
    markers = re.findall(r"\[\[AUTHOR-SUPPLY:[^\]]+\]\]", no_comm)
    checks.append(("author_markers_preserved", len(markers) >= 3, f"count={len(markers)}"))

    # 6. Log checks: zero Overfull \hbox, zero undefined refs/cites, zero missing chars, zero errors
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

    # 7b. Hotfix + Package A/B regression assertions
    checks.append(("no_berger_caveat", "institutional access" not in no_comm and "should be confirmed" not in no_comm, "checked"))
    checks.append(("holm_control_present", "Holm--Bonferroni" in no_comm and "p_{\\mathrm{Holm}}" in no_comm, "checked"))
    checks.append(("sx_def_complete", "denote total daily swaps" in no_comm, "checked"))
    checks.append(("mbb_10000_present", "10{,}000" in no_comm and "sign-flip" in no_comm, "checked"))
    checks.append(("no_wmax_indep_overclaim", "w_{\\max}-independent" not in no_comm, "checked"))
    checks.append(("no_paradox_claim", "paradox" not in no_comm.lower().replace("fig2_c2_two_force_paradox", ""), "checked"))
    checks.append(("no_hub_hold_collision", not re.search(r"columns \$\(h_1, a_\{1,1\}", no_comm), "checked"))
    new_cites = ["Ravi1996", "Kasperski2017", "Chassein2018", "Lachmann2021", "Mulmuley1987", "Camerini1992", "Artmann2017", "Fiorini2025", "Aprile2026", "Markou2019"]
    miss_cites = [c for c in new_cites if c not in no_comm]
    checks.append(("pkg_ab_new_cites_all_10", len(miss_cites) == 0, f"missing={miss_cites}"))
    pdf_txt = subprocess.check_output(["pdftotext", str(PDF), "-"], text=True)
    checks.append(("pdf_sx_def_present", "denote total daily swaps" in " ".join(pdf_txt.split()), "checked"))

    # 8. Exact numeric cross-checks against v9 CSV/JSON (incl. Package A3/A4 & B1/B2/B3)
    e1 = json.loads((DATA / "exp1_frontier_scaling/exp1_frontier_summary.json").read_text())
    hyb = json.loads((DATA / "exp1_frontier_scaling/exp1_fair_hybrid_summary.json").read_text())
    b1 = json.loads((DATA / "theory_b_verification/b1_exact_matching_audit.json").read_text())
    b2 = json.loads((DATA / "theory_b_verification/b2_subdeterminants_audit.json").read_text())
    b3 = json.loads((DATA / "theory_b_verification/b3_tightness_audit.json").read_text())
    e2_sf = pd.read_csv(DATA / "exp2_shadow_prices/exp2_shortfall_summary.csv")
    e2_cal = pd.read_csv(DATA / "exp2_shadow_prices/exp2_shadow_calibration.csv")
    e2_sp = pd.read_csv(DATA / "exp2_shadow_prices/exp2_forecaster_spread.csv")
    e2_dec = pd.read_csv(DATA / "exp2_shadow_prices/exp2_decomposition_summary.csv")
    e3_ms = pd.read_csv(DATA / "exp3_regularized_matrix/exp3_matrix_summary.csv")
    e3_c = pd.read_csv(DATA / "exp3_regularized_matrix/exp3_contrasts_mbb7.csv")
    e2_sf14 = e2_sf[e2_sf["forecaster"] == "lag14"] if "forecaster" in e2_sf.columns else e2_sf[e2_sf["lag"] == 14]
    e2_cal14 = e2_cal[e2_cal["forecaster"] == "lag14"] if "forecaster" in e2_cal.columns else e2_cal[e2_cal["lag"] == 14]

    checks.append(("b1_b2_b3_audits_ok", b1["match_rate"] == 1.0 and b2["bimodular_iff_m_eq_2"] and all(r["exact_tight"] for r in b3["part_b3a_tightness_under_A1"]), f"B1={b1['n_exact_matches']}/{b1['n_budgets_checked']}, B2=m=2..24, B3={len(b3['part_b3a_tightness_under_A1'])}"))

    expected_strings = [
        # Exp 1 real panels
        f"{e1['real_panels']['NYC_HVFHV_2025']['alg1_total_s_median']:.3f}",
        f"{e1['real_panels']['NYC_HVFHV_2025']['milp_frontier_solve_s_median']:.3f}",
        f"{e1['real_panels']['NYC_HVFHV_2025']['speedup_median']:.2f}",
        f"{e1['real_panels']['NYC_Yellow_2025']['alg1_total_s_median']:.3f}",
        f"{e1['real_panels']['NYC_Yellow_2025']['speedup_median']:.2f}",
        f"{e1['real_panels']['London_2025']['alg1_total_s_median']:.3f}",
        f"{e1['real_panels']['London_2025']['speedup_median']:.2f}",
        f"{e1['real_panels']['London_2025']['gap_zero_pct']:.2f}",
        # Exp 1 Fair Hybrid Exact (Package A3)
        f"{hyb['datasets']['NYC_HVFHV_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['NYC_HVFHV_2025']['speedup_hyb_vs_full_median']:.2f}",
        f"{hyb['datasets']['NYC_Yellow_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['NYC_Yellow_2025']['speedup_hyb_vs_full_median']:.2f}",
        f"{hyb['datasets']['London_2025']['hyb_total_s_median']:.3f}",
        f"{hyb['datasets']['London_2025']['speedup_hyb_vs_full_median']:.2f}",
        # Exp 1 stress
        f"{e1['stress_panels']['ChainedB5_m46']['alg1_total_s_median']:.3f}",
        f"{e1['stress_panels']['ChainedB5_m46']['milp_frontier_solve_s_median']:.3f}",
        f"{e1['stress_panels']['ChainedB5_m46']['speedup_median']:.2f}",
        f"{e1['stress_panels']['Synth_Z810_T48_K10_c2']['speedup_median']:.2f}",
        # Exp 2 key values (lag14 + Holm + 5-forecaster spread + decomposition)
        f"{e2_sf14[(e2_sf14.service=='HVFHV')&(e2_sf14.B1==15)]['shortfall_pred_minus_real'].iloc[0]:.1f}",
        f"{e2_sf14[(e2_sf14.service=='HVFHV')&(e2_sf14.B1==15)]['realization_ratio'].iloc[0]:.3f}",
        f"{e2_sf14[(e2_sf14.service=='HVFHV')&(e2_sf14.B1==15)]['p_holm'].iloc[0]:.4f}",
        f"{e2_sf14[(e2_sf14.service=='HVFHV')&(e2_sf14.B1==25)]['real_pool'].iloc[0]:.1f}",
        f"{e2_cal14[(e2_cal14.service=='HVFHV')&(e2_cal14.B==40)]['ratio_pred_over_oracle'].iloc[0]:.3f}",
        f"{e2_cal14[(e2_cal14.service=='Yellow')&(e2_cal14.B==40)]['ratio_pred_over_oracle'].iloc[0]:.3f}",
        f"{e2_sp[(e2_sp.service=='HVFHV')&(e2_sp.forecaster=='raw_lag14')]['sf_15_20'].iloc[0]:.1f}",
        f"{e2_sp[(e2_sp.service=='HVFHV')&(e2_sp.forecaster=='global28')]['WAPE_pct'].iloc[0]:.2f}",
        f"{e2_sp[(e2_sp.service=='Yellow')&(e2_sp.forecaster=='raw_lag14')]['gamma_ratio_B40'].iloc[0]:.3f}",
        f"{e2_dec[(e2_dec.service=='HVFHV')&(e2_dec.forecaster=='lag14')&(e2_dec.B1==15)]['total_gap_orac_minus_real'].iloc[0]:.1f}",
        f"{e2_dec[(e2_dec.service=='HVFHV')&(e2_dec.forecaster=='lag14')&(e2_dec.B1==15)]['shadow_price_gap_orac_minus_pred_B2'].iloc[0]:.1f}",
        # Exp 3 key values
        f"{e3_c[(e3_c.split=='Q3_2025')&(e3_c.service=='HVFHV')&(e3_c.lag==14)&(e3_c.kappa==383.8)&(e3_c.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c[(e3_c.split=='Q3_2025')&(e3_c.service=='Yellow')&(e3_c.lag==14)&(e3_c.kappa==270.0)&(e3_c.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c[(e3_c.split=='Q3_2025')&(e3_c.service=='HVFHV')&(e3_c.lag==14)&(e3_c.kappa==113.8)&(e3_c.contrast=='Joint_DiagL1 - Joint_Plugin')]['p_holm'].iloc[0]:.4f}",
        f"{e3_c[(e3_c.split=='Q3_2025_rolling2208h')&(e3_c.service=='HVFHV')&(e3_c.kappa==383.8)&(e3_c.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_c[(e3_c.split=='Q3_2026')&(e3_c.service=='HVFHV')&(e3_c.kappa==383.8)&(e3_c.contrast=='Joint_Plugin - Myopic_Plugin')]['diff_per_hr'].iloc[0]:.2f}",
        f"{e3_ms[(e3_ms.split=='Q3_2025')&(e3_ms.service=='HVFHV')&(e3_ms.lag==14)&(e3_ms.kappa==113.8)&(e3_ms.policy=='Joint_DiagL1')]['mean_v_net_per_hr'].iloc[0]:.1f}",
        f"{e3_ms[(e3_ms.split=='Q3_2025')&(e3_ms.service=='Yellow')&(e3_ms.lag==14)&(e3_ms.kappa==71.2)&(e3_ms.policy=='Joint_Plugin')]['mean_v_net_per_hr'].iloc[0]:.1f}",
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
