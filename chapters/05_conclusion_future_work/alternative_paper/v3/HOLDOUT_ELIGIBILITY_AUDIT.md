# Holdout Eligibility Audit

> **Historical audit snapshot before D1 freeze.** The NO-GO decision below records the state before the researcher declaration, freeze, amendment approval, and D2 target access. It is superseded as a gate by `STAGE_D_STATUS.md` and `GAP_DECISION.md`; the scoped audit itself remains part of provenance.

**Scope:** repository inventory and Git/history metadata only. No July–
September target labels or outcomes were read.

## Repository evidence

- Raw 2026 HVFHV files exist for Jan through Sep.
- Silver files are present for Jan–May in the visible inventory.
- June raw may exist; this audit does not inspect target labels or score periods.
- Jan–June has direct evidence of development, validation or evaluation use.
- Raw files named `fhvhv_tripdata_2026-07.parquet`, `...-08.parquet`, and
  `...-09.parquet` are present. This audit checked filenames/inventory only,
  not Parquet rows, pickup distributions, or labels.
- The checked Git history for these Raw paths returned no matching commits.
  This is not a usage history because the files may be untracked/ignored and
  analyses may exist outside Git.
- The visible Alternative Paper notebook is
  `notebooks/chapter_05/01_alternative_paper_workflow.ipynb`. Repository
  search found no July–September target reference in the Alternative Paper
  manifests and notes checked for this audit. This does not cover external
  notebooks or copies.
- No existing checksum record for the three candidate Raw files was found in
  the scoped repository search. File identity must be captured before a future
  freeze without reading target values.

This absence is not positive proof of unviewed status. A researcher could have
used data outside the repository.

## Git/history evidence

Recent Alternative-Paper history includes only:

- `38d3b21` — “alt paper C complete”
- `aa6ba8e` — “hướng mới”

The checked history does not establish whether July–September were viewed or
used for research decisions. A separate researcher declaration is required.

## Decision

**At the time of this audit: Stage D NO-GO**, pending confirmation of usage history and protocol approval. The researcher later supplied the declaration and froze the descriptive protocol in `STAGE_D_FREEZE_MANIFEST.json`. D2 was subsequently executed after D-EXEC-001 approval. Current result and checksum evidence are in `STAGE_D2_RESULTS.md` and the D2 run manifest.
The [draft protocol](STAGE_D_PROTOCOL.md) proposes July–September as one
evaluation period if all three months are eligible and unseen. Complete
[researcher declaration](EXTERNAL_DATA_USAGE_DECLARATION.md). Record period,
confirmation evidence, rolling-history sources, and exclusion rules in the
freeze manifest. Candidate label values were not inspected for this audit.
