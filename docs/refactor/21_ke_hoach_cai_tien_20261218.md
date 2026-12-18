# DETOUR — Rà soát 18/12/2026 và kế hoạch cải tiến paper + project

> Ghi chú phương pháp: model hiện tại không đọc trực tiếp PDF. Bản rà soát này đọc **LaTeX source** trong hai file zip (`Main_Report_EN_LaTeX_Source.zip`, `AltPaper_StableTopK_EN_LaTeX_Source.zip`), đối chiếu artifact trong repo, `docs/refactor/`, `chapters/05_conclusion_future_work/`, `data/benchmarks/`, và chạy lại các kiểm tra read-only.

## 1. Kết luận ngắn

**Có việc khẩn cấp, nhưng không phải "paper sai số liệu".** Hai paper đã khá kỷ luật: WP-D2 trong main paper có nêu worst case, alt paper có negative result và giới hạn. Vấn đề P0 nằm ở **provenance/tái lập** và **cách trình bày abstract/WP-M3**, không phải bịa kết quả:

1. **3 protocol tag được paper trích dẫn nhưng không tồn tại trong repo** (chỉ có `v4`, `v6`). Các commit freeze vẫn còn, nên có thể phục hồi tag đúng vị trí.
2. **Lệnh verify trong README submissions fail** nếu chạy `python3` ngoài venv (thiếu `scikit-learn`). Chạy `.venv/bin/python` thì toàn bộ PASS.
3. **Cây làm việc chưa freeze**: `submissions/` untracked, 6 file sửa chưa commit, gồm `manuscript_src/main.tex`, docx, pptx. Nguy cơ mất/không khớp bản nộp.
4. **Abstract main paper chỉ nêu median 3.69% của WP-D2, không nêu worst-cell +70.1%** (80 MiB/10M); body có nêu nhưng abstract/conclusion tạo cảm giác tốt hơn thực tế.
5. **WP-M3 so sánh chưa cân bằng**: Spark có `SparkSession` startup, DuckDB là warm-cache rerun; paper chưa nêu rõ. Đây là lỗi fairness dễ bị reviewer bắt.
6. **Docs/refactor đã cũ**: `13` vẫn ghi "paper riêng mới là dàn ý"; registry 52 dòng chưa có WP-D2/WP-M3/Alt V5–V6.

Ưu tiên: đóng P0 trong **hôm nay** trước khi nộp/bảo vệ; P1 là bổ sung thực nghiệm và viết lại claim trong 1–2 tuần; P2 là CI/đóng gói.

## 2. Bằng chứng rà soát

### 2.1. Lỗi P0 — phải xử lý trước khi nộp

| ID | Vấn đề | Bằng chứng | Ảnh hưởng | Việc cần làm |
|---|---|---|---|---|
| P0-1 | Thiếu protocol tag | `git tag -l` chỉ có `v4-robustness-protocol-frozen`, `v6-frontier-mechanism-frozen`. Paper trích `v5-detour-wp-d2-protocol-frozen` (main `main.tex:97`), và 3 tag `v5-*` (alt `main.tex`, mục Reproducibility) | Reviewer/giảng viên kiểm tag sẽ thấy claim "tagged before execution" không kiểm được; artifact evaluation fail | Tạo lightweight tag tại đúng commit freeze; thêm `docs/refactor/PROTOCOL_TAGS.md` ghi rõ ngày phục hồi và bằng chứng là commit timestamp; không sửa nội dung protocol |
| P0-2 | Lệnh verify trong README fail | `python3 scripts/verify_all.py --artifact` → `ModuleNotFoundError: sklearn`; `.venv/bin/python ...` → **ALL PASSED** | Người chấm làm theo README top-level sẽ thấy FAIL | Sửa README/submission README sang `.venv/bin/python` hoặc yêu cầu activate venv; thêm `make verify-artifact`; lưu log PASS |
| P0-3 | Chưa freeze bản nộp | `git status`: `submissions/` untracked; 6 file modified (main.tex, 4 docx/pptx, build script) | Có thể nộp nhầm bản cũ/mất file; không có checksum | Commit theo nhóm logic; tạo `submission-20261218` tag; sinh `SHA256SUMS`; kiểm page count/font/label trước khi tag |
| P0-4 | Docs/registry lệch hiện trạng | `docs/refactor/13...:15` vẫn ghi paper "chưa phải manuscript"; `01_experiment_registry.csv` 52 dòng, thiếu WP-D2/WP-M3/Alt V5–V6; `06_release_checklist` chỉ phản ánh bản 25/11 | Audit trail không khớp bản nộp; khó trả lời "số này lấy từ đâu" | Cập nhật `13`, `06`, `README` index; thêm dòng registry và `docs/refactor/22_submission_20261218.md` |
| P0-5 | Abstract main paper che worst case WP-D2 | Artifact: 6 cell, median 3.69%, nhưng `80 MiB/10M` = `+70.128%`; chỉ 4/6 cell ≤5%. Abstract (main `main.tex:21`) chỉ nêu median; body `main.tex:126` có nêu | Reviewer cho là cherry-pick median; mất tính trung thực | Thêm vào abstract/conclusion: "median 3.69%, worst +70.1% (80 MiB/10M), 4/6 ≤5%; oracle = AQE 6/6" |
| P0-6 | WP-M3 so sánh không cùng điều kiện | `wp_m3_out_of_core_report.json`: DuckDB là warm rerun (3.166/12.391/32.206 s); Spark `wall_time_note` = "Includes SparkSession startup"; paper `main.tex:158` chỉ nêu 7.8–20.2x | Tỷ số bị thổi phồng; reviewer yêu cầu cold/warm và startup riêng | Thêm cột/bảng cold vs warm, startup included/excluded; nếu không có log cold thì chạy lại n=3 cho cả hai engine; hạ claim nếu cần |

### 2.2. Lỗi P1 — nên sửa trước khi submit hội nghị

| ID | Vấn đề | Bằng chứng | Việc cần làm |
|---|---|---|---|
| P1-1 | n quá nhỏ | ND2 `n=3`; WP-D2 `n=3`, variance 28–51%; WP-M3 `n=1` | Tăng ND2 lên 5; WP-D2 lên 5 cho 6 cell; WP-M3 cold/warm 3 mỗi mức; báo CI và min–max |
| P1-2 | Chưa có AQE threshold sweep trên NYC/10M | Limitation 5 (main `main.tex:190`) thừa nhận; E6.01/E6.02 chỉ là synthetic 2M với 4/64 MiB | Chạy sweep `skewedPartitionThresholdInBytes ∈ {4,16,64,256} MiB`, `skewedPartitionFactor ∈ {2,5,10}` trên S3 10 block; kiểm marker `SortMergeJoin(skew=true)`; so wall-time |
| P1-3 | Thiếu cell 10 MiB/10M | Paper tự nêu break-even ~5.8M row nhưng grid không có cell | Thêm 10 MiB/10M, n=5; nếu kết quả bất lợi, báo là negative result |
| P1-4 | Không có noise-floor A/A trên S3 | `19_same_plan` chỉ synthetic 8 block; main paper dùng ±5% làm ngưỡng thực hành | Chạy A/A 10 block trên S3 (cùng plan, cùng input), báo median |ratio−1|; dùng làm calibration cho CI |
| P1-5 | Thiếu cân bằng bộ nhớ DuckDB/Spark | DuckDB limit 2/4 GiB; Spark 2×1.500 MiB = 3 GiB | Chạy DuckDB 3 GiB hoặc Spark 2×1.000/2.000 MiB; thêm bảng memory parity; nêu rõ không iso-memory |
| P1-6 | Related work/novelty | `12_related_work` và `15_malviya` tự nhận trùng lặp đáng kể; main paper không tuyên bố novelty mạnh (tốt) | Kiểm DOI/trang; thêm bảng "what DETOUR adds" (NYC, OD 2 khóa, protocol, failure boundary), không dùng "first" |
| P1-7 | Alt paper 7 trang, dày | Nhiều đoạn chứng minh inline; appendix tách riêng | Giữ supplementary proof; kiểm page limit MDM; rà lại "four tags" → "five tags" nếu artifact dùng chung |

### 2.3. Điểm đang tốt, không nên phá

- WP-D2 có gate G3 **FAIL** được báo trung thực; không giả claim pass.
- Alt paper có negative result, conditional Neg.%, H2 mechanical caveat, và các giới hạn chọn mẫu.
- Mọi số liệu chính có artifact/CSV/JSON; `make check-tables` và `.venv/bin/python scripts/verify_all.py --artifact` đều PASS.
- Citation key ↔ `refs.bib` không thiếu; alt paper không có undefined ref.
- `identify` (nếu dùng) và cấu trúc PDF 6/7 trang khớp README.

## 3. Kế hoạch P0 — đóng trong hôm nay

### 3.1. Phục hồi tag (không sửa protocol)

Các commit freeze đã tồn tại:

- `4ca150f` — `2026-12-10T16:33:44+07:00` — WP-D2 protocol, trước report `17:05:27`.
- `d9ea3ea` — `2026-12-10T14:18:05+07:00` — WP-A2/A3.
- `31539ac` — `2026-12-10T16:26:00+07:00` — Dataset 2; file yellow đầu tiên có mtime `16:26:23`, khớp footnote "23 s".

Việc làm:

```bash
git tag v5-detour-wp-d2-protocol-frozen 4ca150f
git tag v5-wp-a2-a3-protocol-frozen d9ea3ea
git tag v5-dataset2-confirmatory-frozen 31539ac
git show-ref --tags
```

Dùng **lightweight tag** để không tạo tagger date mới; bằng chứng "trước khi chạy" là commit timestamp, không phải ngày tạo tag. Ghi rõ trong `docs/refactor/PROTOCOL_TAGS.md`:

- Tag được phục hồi ngày 18/12/2026 từ commit freeze gốc.
- Không thay đổi nội dung protocol/JSON.
- Danh sách 5 tag và paper nào dùng tag nào.
- Nếu push remote: `git push origin <tag>` sau khi được duyệt.

Đồng thời sửa mọi chỗ ghi "four SHA-256 protocol tags" thành **năm tag** (hoặc "four tags for alt + one for main" nếu muốn giữ phạm vi từng paper), và sửa `dist/stable-topk-artifact*` đang ghi "three tags".

### 3.2. Sửa lệnh verify và lưu bằng chứng

- Sửa `README.md` (submissions) và `INSTALL_GUIDE.md` nếu có chỗ dùng `python3` trần.
- Thêm target:

```make
verify-artifact:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python scripts/verify_all.py --artifact
```

- Chạy và lưu log:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python scripts/verify_all.py --artifact \
  | tee docs/refactor/evidence/verify_all_artifact_20261218.txt
```

- Kiểm tra Dockerfile.artifact cũng PASS (nếu Docker daemon sẵn sàng).

### 3.3. Freeze bản nộp

1. Rà `git diff` từng file; tách commit:
   - `docs: cập nhật trạng thái paper/submission`
   - `paper: sửa abstract WP-D2 + WP-M3 fairness`
   - `chore: freeze submissions 2026-12-18`
2. Sinh checksum:

```bash
find submissions/01_24520924 -type f -print0 | sort -z | xargs -0 sha256sum > submissions/01_24520924/SHA256SUMS
```

3. Kiểm page count, label, citation, font:

```bash
pdfinfo submissions/.../Main_Report_EN.pdf | grep Pages
pdfinfo submissions/.../AltPaper_StableTopK_EN.pdf | grep Pages
pdftotext ... | grep -E '\?\?|undefined|??'
```

4. Tag `submission-20261218` sau khi tất cả gate dưới đây pass.

### 3.4. Đồng bộ docs và registry

- Cập nhật `docs/refactor/13_paper_release_readiness_20261128.md`: paper đã có manuscript/PDF; nêu rõ main 6 trang, alt 7 trang; trạng thái tag; các giới hạn còn lại.
- Cập nhật `docs/refactor/06_release_checklist.md`: thêm gate cho submission 18/12, không sửa lịch sử 25/11.
- Thêm dòng vào `01_experiment_registry.csv` cho:
  - WP-D2: `data/benchmarks/phase_c/track1_v5_zero_scan_20261210/`
  - WP-M3: `data/benchmarks/phase_c/wp_m3_out_of_core/`
  - Alt V5/V6: `data/benchmarks/alternative_pickup_hotspots/v5|v6/`
- Tạo `docs/refactor/22_submission_20261218.md` bảng **claim → file → lệnh kiểm → kết quả**.

### 3.5. Sửa claim abstract main paper

Thêm vào abstract (không đổi số):

> "Across six held-out cells, median regret is +3.69% vs. the hindsight oracle, but the worst cell is +70.1% (80 MiB/10M) and only 4/6 cells are within 5%; G3 therefore fails."

Đồng thời nêu rõ: oracle = AQE-Skew trong 6/6 cell, nên "regret vs oracle" thực chất là "advisor vs AQE".

### 3.6. Sửa WP-M3

- Thêm bảng 3 mức × 2 engine × (cold, warm), ghi rõ:
  - DuckDB warm page cache; Spark `SparkSession` startup included.
  - DuckDB 2/4 GiB vs Spark 3 GiB tổng; không iso-memory.
- Nếu không có log cold đầy đủ: chạy lại protocol `n=3` cold/warm cho 3 mức; lưu `wp_m3_out_of_core_report_v2.json`.
- Hạ abstract từ "7.8–20.2x" thành "7.8–20.2x khi tính cả startup/warm-cache; chênh lệch steady-state nhỏ hơn" cho đến khi có số cold/warm đủ.

## 4. Kế hoạch P1 — 1–2 tuần

### 4.1. Thực nghiệm ưu tiên cao

1. **AQE threshold sweep trên NYC S3** (10 block, n=5):
   - `skewedPartitionThresholdInBytes`: 4, 16, 64, 256 MiB.
   - `skewedPartitionFactor`: 2, 5, 10.
   - Arms: SMJ, AQE-Coalesce, AQE-Skew; mỗi cấu hình kiểm `has_skew_split` từ final plan.
   - Câu hỏi: split có trigger không; nếu có, split có làm giảm wall-time vượt noise floor không.
   - Đây là phản biện trực tiếp cho limitation 5 và cho kết luận "AQE không trigger".

2. **WP-D2 mở rộng**:
   - Thêm 10 MiB/10M, 20/40/60/80 MiB/10M, n=5.
   - Đo `BroadcastExchange` thực tế, GC time, peak heap; giải thích 80 MiB/10M +70%.
   - Nếu advisor chọn BC sai, sửa rule và báo lại; không giấu cell fail.

3. **Noise floor A/A**:
   - 10 block S3, cùng input/plan/config; báo median và phân vị `|ratio−1|`.
   - Dùng để hiệu chỉnh ngưỡng 5%; nếu noise floor >5%, hạ claim C/B và E/B.

4. **Tăng n**:
   - ND2 Jan: 5 lượt/nhánh.
   - WP-D2: 5 lượt/cell.
   - WP-M3: 3 cold + 3 warm mỗi mức.

5. **Memory parity**:
   - DuckDB `memory_limit=3GiB` hoặc Spark `2×1.000/2.000 MiB`; báo cả hai.
   - Tách `SparkSession` startup khỏi query time.

### 4.2. Viết và định vị

- Related work: kiểm DOI/trang của CIBPartitioner, Flow-Join++, MFTune, Zhang, Malviya; thêm 2 bài gần (2024–2026) về AQE/skew; bảng so sánh 5 cột.
- Định vị đóng góp là **measurement/protocol/failure boundary**, không phải thuật toán mới.
- Thêm "negative results" rõ: Salting chậm hơn; AQE không trigger dưới default; advisor fail 80 MiB/10M.
- Alt paper: kiểm page limit, appendix, anonymization; rà "four tags"; thêm bảng worst-case/CI.

### 4.3. Figures/tables

- Hình WP-D2: thêm annotation worst cell và noise floor.
- Bảng WP-M3: cold/warm/startup.
- Hình alt: kiểm DPI, font, màu; không nhồi chữ.
- Bảng main: thêm cột `max regret`, `cells within 5%`.

## 5. Kế hoạch P2 — project hygiene

1. **CI**: workflow cài `requirements-artifact.lock.txt`, chạy `verify_all --artifact`, `make check-tables`, unit tests; cache pip; không cần Spark.
2. **Make targets**: `verify-artifact`, `check-submission`, `build-submission`, `freeze-submission`.
3. **Build pipeline**: một script sinh PDF/zip từ source chuẩn; ghi `source_sha256` vào manifest; không sửa tay docx/PDF.
4. **Artifact**: hợp nhất `dist/stable-topk-artifact` và `-anon`; cập nhật tag list 5; regenerate `main.tex` từ source hiện hành.
5. **Data/license**: `DATA_STATEMENT.md` (TLC public data, không PII, terms), `LICENSE` MIT, checksum raw.
6. **Repo**: `.gitignore` cho `.venv`, raw data, temp; kiểm file lớn; không commit secret; xóa worktree stale nếu không dùng.
7. **README/AGENTS**: cập nhật lệnh chính xác, thứ tự setup, thời gian chạy ước tính.

## 6. Thứ tự và thời gian

| Thời điểm | Việc | Gate |
|---|---|---|
| Hôm nay (2–3 h) | P0-1 tag, P0-2 verify, P0-3 freeze, P0-4 docs, P0-5 abstract, P0-6 WP-M3 | 5 tag đúng commit; verify PASS; checksum; PDF không lỗi |
| 48 h | Re-export PDF, rà trang/label/citation, tag submission | `submission-20261218`; `SHA256SUMS` khớp |
| 1–2 tuần | P1-1…P1-5 experiments | Kết quả có artifact + gate |
| 2–4 tuần | P1-6/P1-7 viết lại, P2 CI/artifact | Review nội bộ; artifact eval PASS |

## 7. Gate nghiệm thu

- [ ] `git tag -l` có 5 tag; mỗi tag trỏ đúng commit freeze; `PROTOCOL_TAGS.md` giải thích việc phục hồi.
- [ ] `.venv/bin/python scripts/verify_all.py --artifact` → `ALL PASSED`, log lưu.
- [ ] `submissions/01_24520924/SHA256SUMS` khớp toàn bộ file nộp.
- [ ] Main PDF 6 trang, Alt PDF 7 trang; `pdftotext` không có `??`, không undefined ref.
- [ ] `refs.bib` không thiếu key; bảng/hình khớp `make check-tables`.
- [ ] Abstract main paper có worst-case +70.1%, 4/6 ≤5%.
- [ ] WP-M3 có cold/warm/startup; không claim 20.2x như steady-state.
- [ ] Docs `13`, `06`, registry, `22_submission` khớp bản nộp.
- [ ] Không sửa `BigData_thesis_final.docx` (Track 0 đóng băng) trừ khi có quyết định riêng.

## 8. Rủi ro và điểm cần xác nhận

- **Tag phục hồi**: lightweight tag không có ngày; nếu reviewer yêu cầu tag annotated, tạo annotated tag mới với message ghi "restored from commit X on 2026-12-18" và không backdate. Không nên giả ngày.
- **Push remote**: cần duyệt trước khi `git push origin <tag>`.
- **Dữ liệu 2026**: TLC công bố trễ; đã có file đến 2026-09. Không mở thêm tháng sau 09/2026 vì sẽ thành holdout mới.
- **Track 0**: không đưa số P1 vào `BigData_thesis_final.docx` trước bảo vệ; chỉ dùng cho paper mở rộng.
- **WP-M3 cold log**: nếu không tìm thấy raw cold run, phải chạy lại; không dùng số trong chapter5 mà không có artifact.

## 9. Bản đồ claim → evidence (bổ sung vào `22_submission_20261218.md`)

| Claim | Evidence | Lệnh kiểm |
|---|---|---|
| 4.1x BHJ vs SMJ, p=0.0059 | `data/benchmarks/phase_c/s3_10block_20261123/retry_1500m/`, `docs/refactor/evidence/s3_paired_recomputed.json` | `make check-tables`; đọc CSV paired |
| WP-D2 median 3.69%, worst 70.1% | `wp_d2_zero_scan_report.json`, `wp_d2_confirmatory_heldout_summary.csv` | script đọc JSON + tính median/max |
| WP-M3 7.8–20.2x | `wp_m3_out_of_core_report.json` | kiểm `wall_time_note`, cold/warm |
| Alt +0.02241 pp | `FINAL_RESULTS_LEDGER.csv`, `data/benchmarks/alternative_pickup_hotspots/v5/` | `regen_manuscript_tables.py --check` |
| 4 tag/5 tag | `git show-ref --tags`, protocol JSON | `git tag -l`, `sha256sum` |

## 10. Kết luận

Không cần viết lại paper từ đầu. Cần **đóng 6 việc P0** để bản nộp tự vệ được trước kiểm tra provenance, rồi **làm 4 thực nghiệm P1** (AQE threshold, 10 MiB/10M, A/A noise floor, tăng n) để trả lời các phản biện khoa học lớn nhất. P2 chỉ nên làm sau khi P0/P1 ổn định, tránh đẩy rủi ro vào ngày nộp.

## 11. Trạng thái thực hiện 18/12/2026

- [x] Phục hồi 3 tag `v5-*` tại đúng commit freeze; xem `PROTOCOL_TAGS.md`.
- [x] Sửa README submission và thêm `make verify-artifact`.
- [x] Sửa abstract/contribution/bảng main paper: nêu worst-cell +70.1%, 4/6 ≤5%.
- [x] Sửa WP-M3: nêu warm-cache, `SparkSession` startup, không iso-memory.
- [x] Sửa alt paper và dist artifact: "four/three tags" → "five tags", thêm `v5-detour-wp-d2`.
- [x] Regenerate PDF từ HTML bằng Chrome; main 6 trang, alt 7 trang; cập nhật summary 1 trang + docx.
- [x] Cập nhật `13`, `06`, `README`, registry, `22_submission_20261218.md`.
- [x] Chèn calibration 5% bằng diagnostic 8-block same-plan có sẵn (median 4.63%, 4/8 >5%); chưa chạy A/A riêng trên S3.
- [x] Sinh `SHA256SUMS` sau lần chốt file (xem gate bên dưới).
- [ ] Commit/tag bản nộp: chưa thực hiện vì chưa có yêu cầu commit rõ ràng; cần `git add` + `git commit` + tag `submission-20261218` sau khi review.
- [ ] Push tag remote: chưa thực hiện; cần duyệt.
- [ ] P1 experiments: chưa chạy.
