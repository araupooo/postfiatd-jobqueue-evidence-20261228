# Job queue / work scheduling in postfiatd

Pinned upstream commit: `0085a1ff885d6a446369cf73a4430f75af22be55`.
All line citations were taken with `grep -n` / `sed -n` on a local
read-only checkout of that commit; `scripts/verify-upstream-pin.sh`
re-checks every cited file by SHA-256 digest and anchor line.

The harness (`harness/model.py`, Python stdlib only) is a synthetic
miniature of the scheduling rules below. It does not execute postfiatd
and does not link, load, or invoke any upstream binary or library.
Result: **passed 58/58**, digest
`183b76d0e92272f1a6157209e65cb1685ae53e26513c70bd61bf736aa3fea6a4`
(full SHA-256, also in `logs/harness.log` / `logs/harness.json`,
unedited harness output).

## Job types and priority

`enum JobType` (`src/xrpld/core/Job.h:35`) encodes priority by position:
earlier entries are lower priority (`Job.h:39-41`). `jtINVALID = -1`
(`Job.h:37`). The 35 dispatched types run from `jtPACK` (`Job.h:43`,
make a fetch pack for a peer) to `jtADMIN` (`Job.h:77`). Notable
orderings: the client block `jtCLIENT`..`jtCLIENT_WEBSOCKET` sits low
(`Job.h:45-51`); untrusted validation/proposal types sit below their
trusted counterparts (`jtVALIDATION_ut` `Job.h:54` vs `jtVALIDATION_t`
`Job.h:71`; `jtPROPOSAL_ut` `Job.h:60` vs `jtPROPOSAL_t` `Job.h:74`);
ledger acceptance (`jtACCEPT`, `Job.h:73`) outranks object writes
(`jtWRITE`, `Job.h:72`). After `jtADMIN`, 11 special types
(`jtPEER`..`jtNS_WRITE`, `Job.h:80-92`) are not dispatched by the job
pool; they exist for load accounting of work done elsewhere.

## Per-type limits and latency targets

`JobTypes` (`src/xrpld/core/JobTypes.h:31`) registers every enum type
exactly once with a running limit and average/peak latency targets
(`JobTypes.h:76-126`). `maxLimit` is `std::numeric_limits<int>::max()`
(`JobTypes.h:47`), i.e. effectively unbounded. Bounded types include
`jtPACK` 1, `jtPUBOLDLEDGER` 2, `jtLEDGER_REQ`/`jtLEDGER_DATA` 3,
`jtTXN_DATA` 5, `jtREPLAY_REQ` 10, and `jtMISSING_TXN`/
`jtREQUESTED_TXN` 1200 (`JobTypes.h:76-110`). Singleton types (limit 1)
are `jtPACK`, `jtUPDATE_PF`, `jtSWEEP`, `jtNETOP_CLUSTER`,
`jtNETOP_TIMER`. Special types register limit 0, which marks a job as
not dispatched (`src/xrpld/core/JobTypeInfo.h:36`, `special()` at
`JobTypeInfo.h:82`). Per-type runtime state is `waiting`, `running`,
and `deferred` counts plus a `LoadMonitor` seeded with the latency
targets (`src/xrpld/core/JobTypeData.h:42-49`, constructor
`JobTypeData.h:55-76`).

## Ordering inside the queue

Jobs live in a `std::set<Job>` ordered by `Job::operator<`
(`src/xrpld/core/detail/Job.cpp:100-109`), which is deliberately
inverted: a higher `JobType` sorts first, and within one type the
lower job index (older job) sorts first. So set iteration starts at
the highest-priority, oldest job — priority scheduling with FIFO
tie-breaking, no aging or preemption.

## Admission, deferral, dispatch, completion

`JobQueue::addRefCountedJob` (`src/xrpld/core/detail/JobQueue.cpp:82`)
inserts the job, then signals a worker task only if
`waiting + running < limit` for that type; otherwise it increments
`deferred` and the job waits without a signalled task
(`JobQueue.cpp:127-141`). `waiting` is incremented unconditionally.

`getNextJob` (`JobQueue.cpp:328-363`) scans from the highest priority
and runs the first job whose type is below its running limit,
decrementing `waiting` and incrementing `running`. A type at its
limit is skipped rather than blocking the queue, so lower-priority
work proceeds while a saturated type waits — head-of-line blocking is
per-type, not global. The converse risk is starvation: a steady
stream of high-priority jobs can indefinitely postpone low-priority
types such as `jtPACK` or the client block, since there is no aging.

`finishJob` (`JobQueue.cpp:365-386`) releases exactly one deferred
task (signals a worker) if `deferred > 0`, then decrements `running`.
`processTask` (`JobQueue.cpp:388`) ties it together: pick next job
under lock, run it unlocked, then finish under lock, notifying
waiters when the queue drains. `rendezvous` (`JobQueue.cpp:273`)
blocks until no process is active and the set is empty; `stop`
(`JobQueue.cpp:296`) joins the job counter, waits for the same drain
condition, and asserts no coroutines remain suspended.

## Counts and overload signalling

`getJobCount` returns waiting only (`JobQueue.cpp:142-150`);
`getJobCountTotal` returns waiting + running (`JobQueue.cpp:152-160`);
`getJobCountGE` sums waiting at or above a priority
(`JobQueue.cpp:162-176`), which is the natural backpressure probe for
"is anything at least this urgent queued".

Overload is latency-based, not depth-based. Each type's `LoadMonitor`
compares measured average/peak latency against its targets with
strictly-greater comparison, and a zero target disables that arm
(`src/xrpld/core/detail/LoadMonitor.cpp:153-160`) — so types
registered with `0ms, 0ms` targets (e.g. `jtPACK`, `jtTRANSACTION`
has 250/1000ms) can never report overload. `JobQueue::isOverloaded`
(`JobQueue.cpp:206-211`) is true if any type is over target.
`LoadManager` polls this: overloaded raises the local fee, otherwise
it lowers it (`src/xrpld/app/main/LoadManager.cpp:177-186`), and a
stalled server logs the queue JSON (`LoadManager.cpp:145-148`).
`getJson` (`JobQueue.cpp:214-271`) exposes per-type waiting, running,
per-second count, and latency, flagging `over_target` types.

## Observations

- Admission control is signal-based, not rejection-based: jobs are
  never refused for load; excess work is deferred and released one
  task per completion. Queue depth is therefore unbounded in
  principle, bounded in practice by producers and by the fee response
  to latency overload.
- The limit check at admission uses `waiting + running`, while
  dispatch uses `running` alone; the deferred counter bridges the
  two so worker tasks are signalled exactly when capacity frees.
- Latency targets double as the overload definition, so tuning a
  type's targets changes fee behaviour, not just reporting. Types
  with zero targets are invisible to overload detection regardless of
  backlog.
- Upstream test coverage is thin: `src/test/core/JobQueue_test.cpp`
  (166 lines, suite registered at line 163) covers add/run and
  post-stop rejection, not limit deferral, skip-at-limit dispatch, or
  overload transitions. The harness here covers those paths
  synthetically.

## Reproduce

```sh
python3 evidence/2026-12-27-jobqueue/harness/model.py /tmp/harness.json
diff evidence/2026-12-27-jobqueue/logs/harness.json /tmp/harness.json
cd evidence/2026-12-27-jobqueue && sha256sum -c MANIFEST.sha256
bash evidence/2026-12-27-jobqueue/scripts/verify-upstream-pin.sh <upstream-checkout>
```
