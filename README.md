# postfiatd job queue / work scheduling

Technical notes and a synthetic scheduling model for the postfiatd job
queue: `JobType` priority ordering, per-type running limits and latency
targets, admission deferral, skip-at-limit dispatch, waiting/running
counts, and latency-based overload signalling into local fee adjustment.

Pinned upstream commit: `0085a1ff885d6a446369cf73a4430f75af22be55`

- `evidence/2026-12-27-jobqueue/REPORT.md` — findings with pinned line citations
- `evidence/2026-12-27-jobqueue/harness/model.py` — stdlib synthetic model
  (does not execute postfiatd); passed 58/58, digest
  `183b76d0e92272f1a6157209e65cb1685ae53e26513c70bd61bf736aa3fea6a4`
- `evidence/2026-12-27-jobqueue/logs/` — unedited harness output
- `evidence/2026-12-27-jobqueue/scripts/verify-upstream-pin.sh` — upstream
  pin check (invoke via `bash`)
- `evidence/2026-12-27-jobqueue/MANIFEST.sha256` — checksums of the evidence files
- `ci-evidence.md` — what the CI workflows verify

Run:

```sh
python3 evidence/2026-12-27-jobqueue/harness/model.py /tmp/harness.json
cd evidence/2026-12-27-jobqueue && sha256sum -c MANIFEST.sha256
bash evidence/2026-12-27-jobqueue/scripts/verify-upstream-pin.sh <upstream-checkout>
```
