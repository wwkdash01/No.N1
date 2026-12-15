import hashlib
import json
import time

from support import Harness
from test_questions import Runtime


class HelpTests(Harness):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.f.runtime = Runtime()
        self.row = await self.f.running("manual")
        self.work = {"work_id": self.row["id"]}
        self.args = dict(
            **self.work,
            question_id="q1",
            round_number=1,
            key="one",
            expected_version=self.row["version"],
            answer="Two",
        )

    def grant(self, ttl=60, actor="admin"):
        raw = json.dumps(
            self.args, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
        self.bindings["admin"]["reply"] = {
            "actor": actor,
            "request_sha256": hashlib.sha256(raw).hexdigest(),
            "expires_at": time.time() + ttl,
        }
        self.save()

    async def test_reply_cross_entry(self):
        async with self.session() as session:
            names = [t.name for t in (await session.list_tools()).tools]
            self.assertFalse(any("decision" in n or "approve_" in n for n in names))
            self.assertEqual((await self.call("list_questions", self.work))["total"], 1)
            await self.call("reply_question", self.args, "HUMAN_REPLY_REQUIRED")
            self.grant(actor="reader")
            await self.call("reply_question", self.args, "HUMAN_REPLY_REQUIRED")
            self.grant(ttl=-1)
            await self.call("reply_question", self.args, "HUMAN_REPLY_REQUIRED")
            self.grant()
            await self.call(
                "reply_question",
                dict(self.args, answer="Three"),
                "HUMAN_REPLY_REQUIRED",
            )
            receipt = await self.call("reply_question", self.args)
        args = {
            k: v
            for k, v in self.args.items()
            if k not in self.work and k != "question_id"
        }
        url = "/work-items/" + self.row["id"] + "/questions/q1/reply"
        self.assertEqual(receipt, await self.f.req("POST", url, args))
        async with self.session():
            self.assertEqual(receipt, await self.call("reply_question", self.args))
            (item,) = (
                await self.call("list_questions", dict(**self.work, status="answered"))
            )["items"]
            self.assertEqual(item["receipt_id"], receipt["receipt_id"])
        self.assertEqual(len(self.f.runtime.receipts), 1)
        async with self.session("reader"):
            await self.call("reply_question", self.args, "HUMAN_REPLY_REQUIRED")
        async with self.session("scoped"):
            await self.call("list_questions", self.work, "DEPARTMENT_ACCESS_DENIED")

    async def test_observe_takeover_return(self):
        async with self.session():
            change = dict(**self.work, expected_version=self.row["version"])
            await self.call("refresh_approvals", change)

            def next_change(data):
                return dict(**self.work, expected_version=data["work_item"]["version"])

            data = await self.call(
                "takeover_work", dict(**change, key="take", reason="Clarify")
            )
            self.assertEqual(data["work_item"]["state"], "takeover_pending")
            self.f.runtime.state = "cancelled"
            data = await self.call("reconcile_takeover", next_change(data))
            self.assertEqual(data["work_item"]["state"], "human_owned")
            data = await self.call(
                "handback_work",
                dict(**next_change(data), key="back", note="OK", goal="Continue"),
            )
            self.assertEqual(data["work_item"]["state"], "bound")
            self.assertEqual(len(self.f.runtime.runs), 1)
            history = await self.call("get_interventions", self.work)
            self.assertEqual(history["takeovers"][0]["status"], "handed_back")
            await self.call("dispatch_work", next_change(data))
            self.assertEqual(len(self.f.runtime.runs), 2)
