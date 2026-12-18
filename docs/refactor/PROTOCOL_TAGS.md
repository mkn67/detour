# Protocol tags — trạng thái 18/12/2026

Năm tag dưới đây là các mốc freeze protocol được paper trích dẫn. Hai tag `v4` và `v6` đã có sẵn; ba tag `v5` được **phục hồi ngày 18/12/2026** tại đúng commit freeze gốc (không tạo lại protocol, không đổi nội dung).

| Tag | Commit | Thời điểm commit (UTC+7) | Paper / phạm vi | Protocol file & SHA-256 |
|---|---|---|---|---|
| `v4-robustness-protocol-frozen` | `78ba6c488727354ba0926e19a74da1110d49116f` | 2026-12-08 09:43:22 | Robustness V4 (B/E/C, synthetic 2M–10M) | xem `chapters/05_conclusion_future_work/alternative_paper/v4/` |
| `v5-detour-wp-d2-protocol-frozen` | `4ca150f8144c6407e8dba3a5775a7b411070366b` | 2026-12-10 16:33:44 | Main paper WP-D2 Zero-Scan Advisor | `chapters/03_pipeline_skew_benchmarks/track1_v5_zero_scan/protocol_wp_d2_zero_scan.json` — `8f13060fc9404b5fabbbcb3d1703a7f92a72830296a4064cd51a928ba8587d8e` |
| `v5-wp-a2-a3-protocol-frozen` | `d9ea3ea702449d30ab1f7a1b9f1130b7aa1e8fef` | 2026-12-10 14:18:05 | Alt paper WP-A2/A3 (Estimand 2, Swap-Risk) | `chapters/05_conclusion_future_work/alternative_paper/v5/protocol_wp_a2_a3_frozen.json` — `4d8c8078a86d85b311d83717f8cd40499381ad2d1cdae5bae4ec9928fb0aab9e` |
| `v5-dataset2-confirmatory-frozen` | `31539ac00e890d24da798f4303595878f2e46571` | 2026-12-10 16:26:00 | Alt paper zero-shot Yellow Taxi | `chapters/05_conclusion_future_work/alternative_paper/v5/protocol_dataset2_yellow_confirmatory.json` — `6872d865029e59714c186d75a00272d14e1a02c3edb992ba16895da035beb244` |
| `v6-frontier-mechanism-frozen` | `04028cf49dff0b69bdbf7f23da537409f6bad02b` | 2026-12-17 10:23:50 | Alt paper V6 Pareto/mechanism audit | `chapters/05_conclusion_future_work/alternative_paper/v6/protocol_v6_frontier_frozen.json` — `9e4a798a6e041429d4803619836b4f290f767547a111bdb61e9d80e68bb85e8f` |

## Ghi chú phục hồi

- Ba tag `v5-*` được tạo lại dưới dạng **lightweight tag** tại commit freeze gốc. Không backdate tagger date; bằng chứng "freeze trước khi chạy" là commit timestamp, không phải ngày tạo ref.
- `v5-dataset2` khớp footnote của alt paper: commit `16:26:00`; file Yellow đầu tiên có mtime `16:26:23` (23 giây sau freeze).
- `v5-detour-wp-d2` khớp main paper: commit `16:33:44`; report WP-D2 ghi `17:05:27`.
- Nếu cần công bố remote: `git push origin <tag>` sau khi được duyệt. Kiểm tra bằng `git show-ref --tags`.

## Lệnh kiểm

```bash
git tag -l
for t in v4-robustness-protocol-frozen v5-detour-wp-d2-protocol-frozen v5-wp-a2-a3-protocol-frozen v5-dataset2-confirmatory-frozen v6-frontier-mechanism-frozen; do
  printf '%s -> %s\n' "$t" "$(git rev-parse "$t^{commit}")"
done
```
