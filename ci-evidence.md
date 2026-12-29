# CI evidence

Two workflows under `.github/workflows/`:

- `ci.yml` — reruns the harness and diffs JSON + log byte-for-byte
  against `evidence/2026-12-27-jobqueue/logs/`, greps for
  `passed 58/58` and the full digest
  `183b76d0e92272f1a6157209e65cb1685ae53e26513c70bd61bf736aa3fea6a4`,
  verifies `MANIFEST.sha256`, runs the upstream pin script via `bash`
  (a web upload may drop the executable bit; the script prints
  `PIN-SKIP` and exits 0 when no upstream checkout is supplied), and
  repeats the harness + manifest check from a clean copy.
- `tamper-abort.yml` — verifies the clean manifest passes, then
  appends a byte to a copy of `REPORT.md` and requires
  `sha256sum -c MANIFEST.sha256` to fail (exit 1); also invokes the
  pin script via `bash`.

Local equivalents were run before packaging; see
`evidence/2026-12-27-jobqueue/clean-clone-transcript.txt`.
