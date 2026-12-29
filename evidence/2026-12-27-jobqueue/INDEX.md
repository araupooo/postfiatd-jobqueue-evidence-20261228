# Index — job queue / work scheduling evidence

Pinned upstream commit: `0085a1ff885d6a446369cf73a4430f75af22be55`
Harness result: passed 58/58, digest
`183b76d0e92272f1a6157209e65cb1685ae53e26513c70bd61bf736aa3fea6a4`

| File | Contents |
|---|---|
| `REPORT.md` | Findings: job types/priority, limits, ordering, admission/deferral/dispatch, counts, overload and fee response, with pinned line citations |
| `INDEX.md` | This index |
| `harness/model.py` | Synthetic stdlib model of the scheduling rules; does not execute postfiatd |
| `logs/harness.json` | Unedited harness output (JSON): 58 checks, passed/total, full digest |
| `logs/harness.log` | Unedited harness output (text): one PASS line per check, passed 58/58, full digest |
| `scripts/verify-upstream-pin.sh` | SHA-256 + anchor-line verification of the 12 cited upstream files; invoke via `bash` |
| `clean-clone-transcript.txt` | Clean-copy rerun transcript: byte-identical logs, manifest 7 OK, tamper exit 1 |
| `MANIFEST.sha256` | SHA-256 of the other 7 files in this directory |

Cited upstream files (12): `src/xrpld/core/Job.h`,
`src/xrpld/core/detail/Job.cpp`, `src/xrpld/core/JobQueue.h`,
`src/xrpld/core/detail/JobQueue.cpp`, `src/xrpld/core/JobTypes.h`,
`src/xrpld/core/JobTypeInfo.h`, `src/xrpld/core/JobTypeData.h`,
`src/xrpld/core/LoadMonitor.h`,
`src/xrpld/core/detail/LoadMonitor.cpp`,
`src/xrpld/app/main/LoadManager.cpp`,
`src/xrpld/app/main/LoadManager.h`, `src/test/core/JobQueue_test.cpp`.
