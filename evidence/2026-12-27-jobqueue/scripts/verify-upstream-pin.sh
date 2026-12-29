#!/bin/sh
# Verify cited upstream files against the pinned commit
# 0085a1ff885d6a446369cf73a4430f75af22be55 by SHA-256 digest and anchor line.
# Usage: bash verify-upstream-pin.sh <upstream-checkout-dir>
# Invoke via bash/sh explicitly: a web upload may drop the executable bit.
set -eu

UP="${1:-${UPSTREAM_DIR:-}}"
if [ -z "$UP" ] || [ ! -d "$UP" ]; then
    echo "PIN-SKIP: no upstream checkout supplied (arg or UPSTREAM_DIR)"
    exit 0
fi

cd "$UP"
sha256sum -c - <<'EOF'
dc658a7dbcf1687110c2f080607fc54f6323fe7339c1e75eb33b15ae2709081f  src/xrpld/core/Job.h
554606db48d78f3347ab4bd08f878605a013fd968a82d097323a1c2ee7942554  src/xrpld/core/detail/Job.cpp
964fed4d506bee6029ad32dd970bd7086c3c681b2bc20f3d931d594cd8d11fc6  src/xrpld/core/JobQueue.h
5485c06383a1520e7679c5c16a2f0d1d9736278dceb2b511043bb9c55c7e809b  src/xrpld/core/detail/JobQueue.cpp
98e7cd576f0d22ae8503f45e37ddc753367fc0f5bd19b9e82166ebf46a0d4fce  src/xrpld/core/JobTypes.h
897930a471b00d25d4ec5c31cff6c2aec966fba6937eaaa9edb50514bedf9a73  src/xrpld/core/JobTypeInfo.h
a62309bd63536d03eef7df85e8138fb15547b51c8571eb33c332ae65b058769c  src/xrpld/core/JobTypeData.h
210b0ae9094b9a1d892f5b9e779ab5b4ef01b213ed1ecc8cecacc5dedeaf589a  src/xrpld/core/LoadMonitor.h
89c9af7acd09a668e791124a65e186cb0f7b117fc53fcd5576239ce762e45cec  src/xrpld/core/detail/LoadMonitor.cpp
72ddd0a5bc77f6b3ec29f88fc55583391853992fa66d39b958bf437038c191f0  src/xrpld/app/main/LoadManager.cpp
5665f16a42a3ac918e6d3f0a429c8c0facebdb9f21dd2610621ac8f09951e54f  src/xrpld/app/main/LoadManager.h
454654142231536f787ec67f700b27f43a9e3ea62b35615fe88690832451f991  src/test/core/JobQueue_test.cpp
EOF

anchor() {
    file="$1"; line="$2"; text="$3"
    actual="$(sed -n "${line}p" "$file")"
    case "$actual" in
        *"$text"*) echo "anchor OK $file:$line" ;;
        *) echo "anchor FAIL $file:$line expected substring: $text"; echo "  got: $actual"; exit 1 ;;
    esac
}

anchor src/xrpld/core/Job.h 35 "enum JobType {"
anchor src/xrpld/core/Job.h 37 "jtINVALID = -1"
anchor src/xrpld/core/Job.h 43 "jtPACK,"
anchor src/xrpld/core/Job.h 77 "jtADMIN,"
anchor src/xrpld/core/detail/Job.cpp 100 "Job::operator<(Job const& j) const"
anchor src/xrpld/core/detail/Job.cpp 108 "return mJobIndex < j.mJobIndex;"
anchor src/xrpld/core/JobQueue.h 57 "class JobQueue : private Workers::Callback"
anchor src/xrpld/core/JobQueue.h 218 "isOverloaded();"
anchor src/xrpld/core/detail/JobQueue.cpp 82 "JobQueue::addRefCountedJob("
anchor src/xrpld/core/detail/JobQueue.cpp 129 "m_workers.addTask();"
anchor src/xrpld/core/detail/JobQueue.cpp 142 "JobQueue::getJobCount(JobType t) const"
anchor src/xrpld/core/detail/JobQueue.cpp 162 "JobQueue::getJobCountGE(JobType t) const"
anchor src/xrpld/core/detail/JobQueue.cpp 206 "JobQueue::isOverloaded()"
anchor src/xrpld/core/detail/JobQueue.cpp 328 "JobQueue::getNextJob(Job& job)"
anchor src/xrpld/core/detail/JobQueue.cpp 365 "JobQueue::finishJob(JobType type)"
anchor src/xrpld/core/detail/JobQueue.cpp 441 "JobQueue::getJobLimit(JobType type)"
anchor src/xrpld/core/JobTypes.h 47 "int maxLimit = std::numeric_limits<int>::max();"
anchor src/xrpld/core/JobTypes.h 76 "add(jtPACK,"
anchor src/xrpld/core/JobTypes.h 109 "add(jtMISSING_TXN,"
anchor src/xrpld/core/JobTypeInfo.h 82 "special() const"
anchor src/xrpld/core/JobTypeData.h 49 "int deferred;"
anchor src/xrpld/core/detail/LoadMonitor.cpp 153 "LoadMonitor::isOverTarget("
anchor src/xrpld/core/detail/LoadMonitor.cpp 158 "mTargetLatencyPk > 0ms"
anchor src/xrpld/app/main/LoadManager.cpp 177 "if (app_.getJobQueue().isOverloaded())"
anchor src/xrpld/app/main/LoadManager.cpp 181 "raiseLocalFee()"
anchor src/xrpld/app/main/LoadManager.cpp 185 "lowerLocalFee()"
anchor src/test/core/JobQueue_test.cpp 163 "BEAST_DEFINE_TESTSUITE(JobQueue, core, ripple);"

echo "PIN VERIFICATION PASSED commit 0085a1ff885d6a446369cf73a4430f75af22be55"
