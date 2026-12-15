"""Hot paths (bid, payment, ledger, auth, realtime) take no deferred shortcuts."""
import os

from helpers import PAYLOAD, rm, tmpdir, write

from runtime import hotpath, registry, workflow  # noqa: E402

FUND = os.path.join(PAYLOAD, "skills", "builder", "fundamentals", "SKILL.md")
BUILDER = os.path.join(PAYLOAD, "agents", "aos-builder.md")

DIFF = """\
diff --git a/app/api/bids/place.ts b/app/api/bids/place.ts
--- a/app/api/bids/place.ts
+++ b/app/api/bids/place.ts
@@ -1,2 +1,4 @@
 const x = 1;
+// ponytail: read-modify-write on the high bid; add a row lock if bids collide
+const y = 2;
diff --git a/components/Button.tsx b/components/Button.tsx
--- a/components/Button.tsx
+++ b/components/Button.tsx
@@ -1 +1,2 @@
+// ponytail: one size only; add variants when a second size ships
"""

TEST_DIFF = """\
diff --git a/tests/bids.test.ts b/tests/bids.test.ts
--- a/tests/bids.test.ts
+++ b/tests/bids.test.ts
@@ -0,0 +1,2 @@
+it("two concurrent bids leave one winner", async () => {
+  await Promise.all([bid(a), bid(b)]);
"""


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_hot_paths_are_recognised_by_path():
    for p in ("app/api/bids/place.ts", "lib/payments/stripe.ts", "src/server/ledger.ts",
              "app/(admin)/admin/payouts/page.tsx", "lib/auth/session.ts",
              "supabase/migrations/0051_auction_close.sql", "src/realtime/socket.ts"):
        assert hotpath.is_hot(p), p
    for p in ("components/Button.tsx", "app/buyer-v9-lot.css", "README.md", "lib/format/date.ts",
              "app/(bidder)/account/_views/profile.tsx", ".claude/skills/auth/SKILL.md",
              "docs/payments.md"):
        assert not hotpath.is_hot(p), p


def test_only_new_markers_on_hot_files_are_flagged():
    r = hotpath.analyze(DIFF)
    assert r["hot_files"] == ["app/api/bids/place.ts"]
    assert len(r["hot_markers"]) == 1
    assert r["hot_markers"][0]["file"] == "app/api/bids/place.ts"
    assert r["hot_markers"][0]["line"] == 2
    assert not r["concurrency_test"]


def test_a_concurrency_test_in_the_diff_is_seen():
    assert hotpath.analyze(DIFF + TEST_DIFF)["concurrency_test"]


def test_the_audit_fails_a_hot_diff_with_markers_no_concurrency_test_and_no_scale_review():
    hot = hotpath.analyze(DIFF)
    art = [{"agent": "builder", "status": "ok", "summary": "done", "evidence": ["npm test -> 12 passed"],
            "tests_run": 12}]
    res = workflow.completion_audit({"id": 1}, art, hot=hot)
    joined = " ".join(res["findings"])
    assert res["verdict"] != "COMPLETED"
    assert "ponytail" in joined and "app/api/bids/place.ts:2" in joined
    assert "concurrency test" in joined
    assert "scale-review" in joined


def test_the_audit_passes_a_hot_diff_done_right():
    hot = hotpath.analyze(DIFF.replace("+// ponytail: read-modify-write on the high bid; add a row lock if bids collide\n", "")
                          + TEST_DIFF)
    art = [{"agent": "reviewer", "status": "ok", "summary": "scale: 1 bid -> 1 row lock, no fan-out",
            "evidence": ["npm test -> 13 passed"], "tests_run": 13}]
    assert workflow.completion_audit({"id": 1}, art, hot=hot)["verdict"] == "COMPLETED"


def test_owner_approval_lets_a_hot_marker_through():
    hot = hotpath.analyze(DIFF + TEST_DIFF)
    art = [{"agent": "reviewer", "status": "ok", "summary": "scale: ok", "evidence": ["x"], "tests_run": 1}]
    res = workflow.completion_audit({"id": 1}, art, hot=hot, allow_hot_markers=True)
    assert res["verdict"] == "COMPLETED", res["findings"]


def test_a_project_can_extend_the_hot_patterns():
    d = tmpdir()
    try:
        cfg = write(os.path.join(d, "hotpath.json"), '{"extra": ["consignment"]}')
        assert hotpath.is_hot("lib/consignment/close.ts", hotpath.patterns(cfg))
        assert not hotpath.is_hot("lib/consignment/close.ts", hotpath.patterns(None))
    finally:
        rm(d)


def test_untracked_files_count_as_added():
    r = hotpath.analyze("", untracked={"lib/payments/refund.ts": "// ponytail: no idempotency key\n"})
    assert r["hot_files"] == ["lib/payments/refund.ts"]
    assert r["hot_markers"][0]["line"] == 1


def test_fundamentals_carries_the_hot_path_rules_and_no_marker_licence():
    text = _read(FUND)
    low = text.lower()
    assert "## 7. hot paths" in low
    for needle in ("bid", "payment", "ledger", "n+1", "read-modify-write", "per instance",
                   "poll", "whole table", "concurrency test", "idempotency key"):
        assert needle in low, needle
    assert "mark the ceiling with a `ponytail:`" not in low, "fundamentals still licenses markers"
    assert "lazy" not in low, "fundamentals still defers to a lazy skill"


def test_no_lazy_posture_remains():
    assert not os.path.exists(os.path.join(PAYLOAD, "skills", "shared", "lazy"))
    for d in ("skills", "agents"):
        for root, _dirs, files in os.walk(os.path.join(PAYLOAD, d)):
            for f in files:
                if f.endswith(".md"):
                    body = _read(os.path.join(root, f))
                    for ref in ("project/lazy", "shared/lazy"):
                        assert ref not in body, (os.path.join(root, f), ref)


def test_a_marker_off_the_hot_path_is_a_warning_not_a_failure():
    hot = hotpath.analyze(DIFF + TEST_DIFF)
    art = [{"agent": "reviewer", "status": "ok", "summary": "scale: ok", "evidence": ["x"], "tests_run": 1}]
    res = workflow.completion_audit({"id": 1}, art, hot=hot, allow_hot_markers=True)
    assert res["verdict"] == "COMPLETED", res["findings"]
    assert any("components/Button.tsx:1" in w for w in res["warnings"]), res["warnings"]


def test_hot_tasks_route_scale_review_to_the_reviewer():
    real = workflow.agent_mode
    workflow.agent_mode = lambda: "multi"
    try:
        p = workflow.plan("fix the payout ledger totals when two admins settle a bid at once")
    finally:
        workflow.agent_mode = real
    rev = {sk for s in p["stages"] if s["agent"] == "reviewer" for sk in s["skills"]}
    assert "reviewer/scale-review" in rev, rev
    bld = {sk for s in p["stages"] if s["agent"] == "builder" for sk in s["skills"]}
    assert "builder/fundamentals" in bld, bld
