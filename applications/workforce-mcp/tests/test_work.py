import time

from support import Harness


class WorkTests(Harness):
    async def action(self, op, row, **args):
        return (
            await self.call(
                op + "_work",
                dict(work_id=row["id"], expected_version=row["version"], **args),
            )
        )["work_item"]

    async def running(self):
        self.create = dict(
            key="one",
            title="Check",
            goal="Review",
            department_id=self.f.dep,
            work_type="review",
            sample="first-item",
        )
        row = (await self.call("create_work", self.create))["work_item"]
        self.assertEqual(
            row, (await self.call("create_work", self.create))["work_item"]
        )
        await self.call(
            "create_work",
            dict(self.create, title="Other"),
            "WORK_ITEM_IDEMPOTENCY_CONFLICT",
        )
        assigned = await self.action("assign", row, employee="employee")
        self.assertEqual(len(self.f.runtime.runs), 0)
        run = await self.action("dispatch", assigned)
        self.assertEqual(run, await self.action("dispatch", assigned))
        self.assertEqual(len(self.f.runtime.runs), 1)
        return run

    def grant(self, args, actor="admin", ttl=60):
        self.bindings["admin"]["review"] = dict(
            actor=actor, request=args, expires_at=time.time() + ttl
        )
        self.save()

    async def test_independent_review_and_original_round(self):
        async with self.session():
            run = await self.running()
            self.f.runtime.state = "succeeded"
            row = await self.action("refresh", run)
            self.assertEqual(row["status"], "awaiting_review")
            review = dict(
                work_id=row["id"],
                round_number=1,
                expected_version=row["version"],
                decision="reject",
                note="Missing source",
            )
            await self.call(
                "confirm_work", dict(review, confirmed=True), "INVALID_ARGUMENTS"
            )
            await self.call("confirm_work", review, "HUMAN_DECISION_REQUIRED")
            self.grant(review, "reader")
            await self.call("confirm_work", review, "HUMAN_DECISION_REQUIRED")
            self.grant(review, ttl=-1)
            await self.call("confirm_work", review, "REVIEW_EXPIRED")
            self.grant(review)
            await self.call(
                "confirm_work",
                dict(review, decision="accept"),
                "HUMAN_DECISION_REQUIRED",
            )
            await self.call(
                "confirm_work",
                dict(review, note="Different"),
                "HUMAN_DECISION_REQUIRED",
            )
            rejected = (await self.call("confirm_work", review))["work_item"]
            self.assertEqual(rejected["status"], "changes_requested")
            next_round = await self.action(
                "rework", rejected, key="fix", goal="Cite source"
            )
            replay = await self.call("confirm_work", review)
            self.assertEqual(replay["work_item"], next_round)
            self.assertEqual(replay["rounds"][0]["decision"]["decision"], "reject")
            self.assertEqual(len(self.f.runtime.runs), 1)
            new = await self.action(
                "refresh", await self.action("dispatch", next_round)
            )
            stale = dict(review, expected_version=new["version"], decision="accept")
            self.grant(stale)
            await self.call("confirm_work", stale, "STALE_REVIEW")
            accept = dict(stale, round_number=2, note="Checked")
            self.grant(accept)
            completed = await self.call("confirm_work", accept)
            self.assertEqual(completed, await self.call("confirm_work", accept))
            self.assertEqual(completed["work_item"]["status"], "completed")
            self.assertEqual(len(self.f.runtime.runs), 2)
            response = await self.f.req("GET", "/work-items/" + row["id"])
            self.assertEqual(
                sum(x["kind"] == "human_decision" for x in response["events"]), 2
            )
        async with self.session("reader"):
            self.assertEqual((await self.call("list_work", {"limit": 1}))["total"], 1)
            self.assertEqual(
                len((await self.call("get_work", {"work_id": row["id"]}))["rounds"]), 2
            )
            artifact = dict(work_id=row["id"], round_number=1, artifact_id="result")
            self.assertEqual(
                (await self.call("get_artifact", artifact))["text"].encode(),
                self.f.runtime.blob,
            )
            self.f.runtime.bad = True
            await self.call("get_artifact", artifact, "ARTIFACT_INTEGRITY_FAILED")
            await self.call("create_work", self.create, "ADMIN_REQUIRED")
        async with self.session("scoped"):
            await self.call(
                "get_work", {"work_id": row["id"]}, "DEPARTMENT_ACCESS_DENIED"
            )

    async def test_retry(self):
        async with self.session():
            run = await self.running()
            self.f.runtime.state = "failed"
            failed = await self.action("refresh", run)
            retry = dict(
                work_id=run["id"],
                expected_version=failed["version"],
                key="retry",
                goal="Try again",
            )
            prepared = await self.call("retry_work", retry)
            self.assertEqual(prepared, await self.call("retry_work", retry))
            await self.call(
                "retry_work", dict(retry, goal="Change"), "REWORK_IDEMPOTENCY_CONFLICT"
            )
            self.assertEqual(len(self.f.runtime.runs), 1)
            await self.action("dispatch", prepared["work_item"])
            self.assertEqual(len(self.f.runtime.runs), 2)
