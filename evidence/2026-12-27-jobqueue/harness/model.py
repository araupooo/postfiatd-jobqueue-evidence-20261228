#!/usr/bin/env python3
"""Synthetic model of postfiatd job queue / work scheduling.

Stdlib only. This harness does NOT execute postfiatd and does not link,
load, or invoke any upstream binary or library. It re-implements, in
miniature, the scheduling rules read from the pinned upstream sources:

  src/xrpld/core/Job.h               JobType enum (priority = position)
  src/xrpld/core/detail/Job.cpp      Job ordering operators
  src/xrpld/core/JobTypes.h          per-type limit / latency targets
  src/xrpld/core/JobTypeInfo.h       limit 0 = special (not dispatched)
  src/xrpld/core/JobTypeData.h       waiting / running / deferred counts
  src/xrpld/core/JobQueue.h          queue interface
  src/xrpld/core/detail/JobQueue.cpp add / next / finish / counts / overload
  src/xrpld/core/detail/LoadMonitor.cpp  latency target comparison
  src/xrpld/app/main/LoadManager.cpp overload -> raise local fee, else lower

Pinned upstream commit: 0085a1ff885d6a446369cf73a4430f75af22be55
Usage: python3 model.py [output.json]
Prints one PASS/FAIL line per check, then passed/total and a full
SHA-256 digest of the canonical results.
"""
import hashlib
import json
import sys

MAX_LIMIT = 2**31 - 1  # std::numeric_limits<int>::max() (JobTypes.h:47)

# JobType enum order, Job.h:35-95. Earlier = lower priority.
# jtINVALID = -1; dispatched types run jtPACK..jtADMIN; the rest are
# special types not dispatched by the job pool (Job.h:80-92).
ENUM_ORDER = [
    "jtPACK", "jtPUBOLDLEDGER", "jtCLIENT", "jtCLIENT_SUBSCRIBE",
    "jtCLIENT_FEE_CHANGE", "jtCLIENT_CONSENSUS", "jtCLIENT_ACCT_HIST",
    "jtCLIENT_RPC", "jtCLIENT_WEBSOCKET", "jtRPC", "jtSWEEP",
    "jtVALIDATION_ut", "jtMANIFEST", "jtUPDATE_PF", "jtTRANSACTION_l",
    "jtREPLAY_REQ", "jtLEDGER_REQ", "jtPROPOSAL_ut", "jtREPLAY_TASK",
    "jtTRANSACTION", "jtMISSING_TXN", "jtREQUESTED_TXN", "jtBATCH",
    "jtLEDGER_DATA", "jtADVANCE", "jtPUBLEDGER", "jtTXN_DATA", "jtWAL",
    "jtVALIDATION_t", "jtWRITE", "jtACCEPT", "jtPROPOSAL_t",
    "jtNETOP_CLUSTER", "jtNETOP_TIMER", "jtADMIN",
    # special, not dispatched by the job pool
    "jtPEER", "jtDISK", "jtTXN_PROC", "jtOB_SETUP", "jtPATH_FIND",
    "jtHO_READ", "jtHO_WRITE", "jtGENERIC",
    "jtNS_SYNC_READ", "jtNS_ASYNC_READ", "jtNS_WRITE",
]
PRIORITY = {name: i for i, name in enumerate(ENUM_ORDER)}
SPECIAL = ENUM_ORDER[ENUM_ORDER.index("jtPEER"):]

# JobTypes.h:76-126 registration table: name -> (limit, avg_ms, peak_ms).
# Types absent here (jtSWEEP is present; jtVALIDATION_ut present) -- every
# enum type except jtINVALID is registered exactly once.
TABLE = {
    "jtPACK": (1, 0, 0), "jtPUBOLDLEDGER": (2, 10000, 15000),
    "jtVALIDATION_ut": (MAX_LIMIT, 2000, 5000),
    "jtMANIFEST": (MAX_LIMIT, 2000, 5000),
    "jtTRANSACTION_l": (MAX_LIMIT, 100, 500),
    "jtREPLAY_REQ": (10, 250, 1000), "jtLEDGER_REQ": (3, 0, 0),
    "jtPROPOSAL_ut": (MAX_LIMIT, 500, 1250),
    "jtREPLAY_TASK": (MAX_LIMIT, 0, 0), "jtLEDGER_DATA": (3, 0, 0),
    "jtCLIENT": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_SUBSCRIBE": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_FEE_CHANGE": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_CONSENSUS": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_ACCT_HIST": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_RPC": (MAX_LIMIT, 2000, 5000),
    "jtCLIENT_WEBSOCKET": (MAX_LIMIT, 2000, 5000),
    "jtRPC": (MAX_LIMIT, 0, 0), "jtUPDATE_PF": (1, 0, 0),
    "jtTRANSACTION": (MAX_LIMIT, 250, 1000),
    "jtBATCH": (MAX_LIMIT, 250, 1000), "jtADVANCE": (MAX_LIMIT, 0, 0),
    "jtPUBLEDGER": (MAX_LIMIT, 3000, 4500), "jtTXN_DATA": (5, 0, 0),
    "jtWAL": (MAX_LIMIT, 1000, 2500),
    "jtVALIDATION_t": (MAX_LIMIT, 500, 1500),
    "jtWRITE": (MAX_LIMIT, 1750, 2500), "jtACCEPT": (MAX_LIMIT, 0, 0),
    "jtPROPOSAL_t": (MAX_LIMIT, 100, 500), "jtSWEEP": (1, 0, 0),
    "jtNETOP_CLUSTER": (1, 9999, 9999), "jtNETOP_TIMER": (1, 999, 999),
    "jtADMIN": (MAX_LIMIT, 0, 0),
    "jtMISSING_TXN": (1200, 0, 0), "jtREQUESTED_TXN": (1200, 0, 0),
    "jtPEER": (0, 200, 2500), "jtDISK": (0, 500, 1000),
    "jtTXN_PROC": (0, 0, 0), "jtOB_SETUP": (0, 0, 0),
    "jtPATH_FIND": (0, 0, 0), "jtHO_READ": (0, 0, 0),
    "jtHO_WRITE": (0, 0, 0), "jtGENERIC": (0, 0, 0),
    "jtNS_SYNC_READ": (0, 0, 0), "jtNS_ASYNC_READ": (0, 0, 0),
    "jtNS_WRITE": (0, 0, 0),
}


def job_lt(a, b):
    """Job::operator< (detail/Job.cpp:100-109): higher type sorts first,
    then lower index first. So std::set begin() is the highest-priority,
    oldest job."""
    if PRIORITY[a[0]] != PRIORITY[b[0]]:
        return PRIORITY[a[0]] > PRIORITY[b[0]]
    return a[1] < b[1]


def sort_jobs(jobs):
    # insertion sort via job_lt to exercise the comparator directly
    out = []
    for job in jobs:
        i = 0
        while i < len(out) and not job_lt(job, out[i]):
            i += 1
        out.insert(i, job)
    return out


class Queue:
    """Miniature of JobQueue add/next/finish/count semantics."""

    def __init__(self):
        self.waiting = {t: 0 for t in ENUM_ORDER}
        self.running = {t: 0 for t in ENUM_ORDER}
        self.deferred = {t: 0 for t in ENUM_ORDER}
        self.job_set = []  # list of (type, index), kept sorted
        self.last_job = 0
        self.tasks_signalled = 0  # m_workers.addTask() calls

    def limit(self, t):
        return TABLE[t][0]

    def add_job(self, t):
        """addRefCountedJob (detail/JobQueue.cpp:127-141): signal a worker
        task iff waiting+running < limit, else defer; waiting always ++."""
        self.last_job += 1
        self.job_set = sort_jobs(self.job_set + [(t, self.last_job)])
        if self.waiting[t] + self.running[t] < self.limit(t):
            self.tasks_signalled += 1
            signalled = True
        else:
            self.deferred[t] += 1
            signalled = False
        self.waiting[t] += 1
        return signalled

    def get_next_job(self):
        """getNextJob (detail/JobQueue.cpp:328-363): scan from highest
        priority; first job whose type is below its running limit runs;
        at-limit types are skipped, not blocking lower priorities."""
        for job in self.job_set:
            t = job[0]
            if self.running[t] < self.limit(t):
                self.waiting[t] -= 1
                self.running[t] += 1
                self.job_set.remove(job)
                return job
        return None

    def finish_job(self, t):
        """finishJob (detail/JobQueue.cpp:365-386): release one deferred
        task if any, then running--."""
        if self.deferred[t] > 0:
            self.deferred[t] -= 1
            self.tasks_signalled += 1
        self.running[t] -= 1

    def get_job_count(self, t):  # waiting only (JobQueue.cpp:142-150)
        return self.waiting[t]

    def get_job_count_total(self, t):  # waiting+running (152-160)
        return self.waiting[t] + self.running[t]

    def get_job_count_ge(self, t):  # waiting at priority >= t (162-176)
        return sum(self.waiting[x] for x in ENUM_ORDER
                   if PRIORITY[x] >= PRIORITY[t])


def is_over_target(avg, peak, target_avg, target_peak):
    """LoadMonitor::isOverTarget (detail/LoadMonitor.cpp:153-160):
    strictly greater, and a zero target disables that arm."""
    return (target_peak > 0 and peak > target_peak) or \
           (target_avg > 0 and avg > target_avg)


def load_manager_action(overloaded):
    """LoadManager.cpp:177-186: overloaded -> raise local fee,
    otherwise lower it."""
    return "raiseLocalFee" if overloaded else "lowerLocalFee"


RESULTS = []


def check(name, actual, expected):
    ok = actual == expected
    RESULTS.append({"name": name, "actual": repr(actual),
                    "expected": repr(expected), "pass": ok})
    print(f"{'PASS' if ok else 'FAIL'} {name} actual={actual!r} "
          f"expected={expected!r}")


def main():
    # --- enum / priority structure (Job.h:35-95) ---
    check("enum-dispatched-count",
          ENUM_ORDER.index("jtADMIN") + 1, 35)
    check("enum-special-count", len(SPECIAL), 11)
    check("enum-total-count", len(ENUM_ORDER), 46)
    check("priority-pack-lowest-dispatched",
          PRIORITY["jtPACK"] < PRIORITY["jtPUBOLDLEDGER"], True)
    check("priority-admin-highest-dispatched",
          PRIORITY["jtADMIN"] > PRIORITY["jtNETOP_TIMER"], True)
    check("priority-trusted-validation-above-untrusted",
          PRIORITY["jtVALIDATION_t"] > PRIORITY["jtVALIDATION_ut"], True)
    check("priority-trusted-proposal-above-untrusted",
          PRIORITY["jtPROPOSAL_t"] > PRIORITY["jtPROPOSAL_ut"], True)
    check("priority-client-block-contiguous",
          [PRIORITY[t] for t in ENUM_ORDER[2:9]], list(range(2, 9)))
    check("priority-accept-above-write",
          PRIORITY["jtACCEPT"] > PRIORITY["jtWRITE"], True)
    # --- registration table (JobTypes.h:76-126) ---
    check("table-covers-every-enum-type",
          sorted(TABLE) == sorted(ENUM_ORDER), True)
    check("table-special-limits-zero",
          all(TABLE[t][0] == 0 for t in SPECIAL), True)
    check("table-dispatched-limits-positive",
          all(TABLE[t][0] > 0 for t in ENUM_ORDER[:35]), True)
    check("table-pack-limit-1", TABLE["jtPACK"][0], 1)
    check("table-puboldledger-limit-2", TABLE["jtPUBOLDLEDGER"][0], 2)
    check("table-ledger-req-limit-3", TABLE["jtLEDGER_REQ"][0], 3)
    check("table-txn-data-limit-5", TABLE["jtTXN_DATA"][0], 5)
    check("table-replay-req-limit-10", TABLE["jtREPLAY_REQ"][0], 10)
    check("table-missing-txn-limit-1200", TABLE["jtMISSING_TXN"][0], 1200)
    check("table-transaction-unbounded", TABLE["jtTRANSACTION"][0], MAX_LIMIT)
    check("table-singleton-types",
          sorted(t for t in ENUM_ORDER[:35] if TABLE[t][0] == 1),
          ["jtNETOP_CLUSTER", "jtNETOP_TIMER", "jtPACK", "jtSWEEP",
           "jtUPDATE_PF"])

    # --- Job ordering (detail/Job.cpp:100-109) ---
    check("order-higher-type-first",
          sort_jobs([("jtPACK", 1), ("jtADMIN", 2)]),
          [("jtADMIN", 2), ("jtPACK", 1)])
    check("order-fifo-within-type",
          sort_jobs([("jtTRANSACTION", 3), ("jtTRANSACTION", 1),
                     ("jtTRANSACTION", 2)]),
          [("jtTRANSACTION", 1), ("jtTRANSACTION", 2),
           ("jtTRANSACTION", 3)])
    check("order-mixed-priority-then-fifo",
          sort_jobs([("jtCLIENT", 1), ("jtACCEPT", 2), ("jtCLIENT", 3),
                     ("jtPACK", 4)]),
          [("jtACCEPT", 2), ("jtCLIENT", 1), ("jtCLIENT", 3),
           ("jtPACK", 4)])
    # --- add / defer (detail/JobQueue.cpp:127-141) ---
    q = Queue()
    check("add-first-pack-signals", q.add_job("jtPACK"), True)
    check("add-second-pack-defers-at-limit-1", q.add_job("jtPACK"), False)
    check("add-deferred-count", q.deferred["jtPACK"], 1)
    check("add-waiting-counts-both", q.waiting["jtPACK"], 2)
    check("add-unbounded-type-always-signals",
          [q.add_job("jtTRANSACTION") for _ in range(3)],
          [True, True, True])
    q2 = Queue()
    sig = [q2.add_job("jtLEDGER_REQ") for _ in range(5)]  # limit 3
    check("add-signals-up-to-limit-then-defers", sig,
          [True, True, True, False, False])
    check("add-deferred-accumulates", q2.deferred["jtLEDGER_REQ"], 2)

    # --- getNextJob skip-at-limit (detail/JobQueue.cpp:328-363) ---
    q3 = Queue()
    q3.add_job("jtPACK")       # index 1, limit 1
    q3.add_job("jtPACK")       # index 2, deferred
    q3.add_job("jtADMIN")      # index 3, highest priority
    check("next-highest-priority-first", q3.get_next_job(), ("jtADMIN", 3))
    check("next-then-pack", q3.get_next_job(), ("jtPACK", 1))
    # jtPACK now running at limit 1; its second job must be skipped
    q3.add_job("jtCLIENT")     # index 4
    check("next-skips-at-limit-type", q3.get_next_job(), ("jtCLIENT", 4))
    check("next-none-when-only-at-limit-remains", q3.get_next_job(), None)
    check("next-waiting-running-after",
          (q3.waiting["jtPACK"], q3.running["jtPACK"]), (1, 1))

    # --- finishJob deferred release (detail/JobQueue.cpp:365-386) ---
    before = q3.tasks_signalled
    q3.finish_job("jtPACK")
    check("finish-releases-one-deferred", q3.deferred["jtPACK"], 0)
    check("finish-signals-worker", q3.tasks_signalled, before + 1)
    check("finish-decrements-running", q3.running["jtPACK"], 0)
    check("next-deferred-pack-now-runnable", q3.get_next_job(),
          ("jtPACK", 2))
    q4 = Queue()
    q4.add_job("jtSWEEP")
    q4.get_next_job()
    before4 = q4.tasks_signalled
    q4.finish_job("jtSWEEP")
    check("finish-no-deferred-no-signal", q4.tasks_signalled, before4)

    # --- counts (detail/JobQueue.cpp:142-176) ---
    q5 = Queue()
    for t in ["jtPACK", "jtCLIENT", "jtCLIENT", "jtADMIN", "jtTRANSACTION"]:
        q5.add_job(t)
    q5.get_next_job()  # jtADMIN runs
    check("count-waiting-only", q5.get_job_count("jtCLIENT"), 2)
    check("count-total-waiting-plus-running",
          q5.get_job_count_total("jtADMIN"), 1)
    check("count-total-client", q5.get_job_count_total("jtCLIENT"), 2)
    check("count-ge-transaction",
          q5.get_job_count_ge("jtTRANSACTION"), 1)
    check("count-ge-client-includes-higher",
          q5.get_job_count_ge("jtCLIENT"), 3)
    check("count-ge-pack-is-all-waiting", q5.get_job_count_ge("jtPACK"), 4)
    # --- overload / latency targets (LoadMonitor.cpp:153-160) ---
    check("over-avg-above-target",
          is_over_target(2001, 0, 2000, 5000), True)
    check("over-avg-equal-target-not-over",
          is_over_target(2000, 5000, 2000, 5000), False)
    check("over-peak-above-target",
          is_over_target(0, 5001, 2000, 5000), True)
    check("over-zero-targets-never-over",
          is_over_target(10**9, 10**9, 0, 0), False)
    check("over-zero-avg-target-peak-arm-only",
          is_over_target(10**9, 4000, 0, 5000), False)
    # jtTRANSACTION targets 250/1000 (JobTypes.h:95)
    check("over-transaction-targets",
          is_over_target(251, 0, *TABLE["jtTRANSACTION"][1:]), True)
    check("over-pack-no-targets",
          is_over_target(10**6, 10**6, *TABLE["jtPACK"][1:]), False)
    # JobQueue::isOverloaded is any-type-over (JobQueue.cpp:206-211);
    # its fee consequence is checked next.
    # --- LoadManager fee response (LoadManager.cpp:177-186) ---
    check("loadmanager-overloaded-raises-fee",
          load_manager_action(True), "raiseLocalFee")
    check("loadmanager-not-overloaded-lowers-fee",
          load_manager_action(False), "lowerLocalFee")

    # --- drain invariant: every signalled+deferred job eventually runs ---
    q6 = Queue()
    for t in ["jtPACK"] * 3 + ["jtLEDGER_REQ"] * 7 + ["jtADMIN"] * 2:
        q6.add_job(t)
    ran = []
    while True:
        job = q6.get_next_job()
        if job is None:
            break
        ran.append(job)
        q6.finish_job(job[0])
    check("drain-all-jobs-run", len(ran), 12)
    check("drain-queue-empty",
          (len(q6.job_set), sum(q6.waiting.values()),
           sum(q6.running.values()), sum(q6.deferred.values())),
          (0, 0, 0, 0))
    check("drain-admin-first", [r[0] for r in ran[:2]],
          ["jtADMIN", "jtADMIN"])

    passed = sum(1 for r in RESULTS if r["pass"])
    total = len(RESULTS)
    canonical = json.dumps(RESULTS, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    print(f"passed {passed}/{total}")
    print(f"digest_sha256 {digest}")
    if len(sys.argv) > 1:
        payload = {
            "model": "synthetic job-queue scheduling model; "
                     "does not execute postfiatd",
            "pinned_commit":
                "0085a1ff885d6a446369cf73a4430f75af22be55",
            "passed": passed, "total": total,
            "digest_sha256": digest, "results": RESULTS,
        }
        with open(sys.argv[1], "w") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
