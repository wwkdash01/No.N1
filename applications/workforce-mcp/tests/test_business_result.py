"""Application outcomes with an in-memory business MCP and a synthetic worker."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from support import Harness


class BusinessResultTests(Harness):
    async def test_direct_and_assigned_result_and_permissions(self):
        ledger = {}
        trace = []

        @asynccontextmanager
        async def session_as(actor="admin"):
            async with self.session(actor):
                trace.append({"session_actor": actor})
                yield

        async def call(name, values=None, error=None):
            result = await self.call(name, values, error)
            item = result.get("work_item", {})
            trace.append(
                {
                    "tool": "non1_" + name,
                    "input": values or {},
                    "output": {
                        k: item[k]
                        for k in (
                            "id",
                            "employee",
                            "state",
                            "version",
                            "round_number",
                            "run_id",
                        )
                        if k in item
                    }
                    or {
                        k: result[k]
                        for k in ("total", "error", "status", "text")
                        if k in result
                    },
                }
            )
            return result

        def business(actor):
            endpoint = FastMCP("synthetic-documents")

            @endpoint.tool()
            def save_document(key: str, text: str) -> dict:
                if actor not in ("operator", "employee"):
                    return {"error": "FORBIDDEN"}
                item = {"id": "document-" + key, "actor": actor, "text": text}
                if ledger.setdefault(key, item) != item:
                    return {"error": "KEY_CONFLICT"}
                return item

            return endpoint

        async def save(actor, key, text):
            async with create_connected_server_and_client_session(
                business(actor)
            ) as session:
                response = await session.call_tool(
                    "save_document", {"key": key, "text": text}
                )
                self.assertFalse(response.isError)
                result = json.loads(response.content[0].text)
                trace.append(
                    {
                        "tool": "save_document",
                        "actor": actor,
                        "input": {"key": key, "text": text},
                        "output": result,
                    }
                )
                return result

        async def counts():
            counts_now = (
                (await call("list_work"))["total"],
                len(self.f.runtime.runs),
                len(ledger),
            )
            trace.append(
                dict(zip(("work", "runs", "documents"), counts_now, strict=True))
            )
            return counts_now

        job = {
            "key": "assigned",
            "title": "Verify document",
            "goal": "Prepare sample",
            "department_id": self.f.dep,
            "work_type": "review",
            "sample": "first-item",
        }
        async with session_as():
            self.assertEqual(await counts(), (0, 0, 0))
            item = await save("operator", "direct", "Sample")
            self.assertEqual(item["actor"], "operator")
            self.assertEqual(item, await save("operator", "direct", "Sample"))
            self.assertEqual(
                await save("operator", "direct", "Changed"), {"error": "KEY_CONFLICT"}
            )
            self.assertEqual(
                await save("reader", "direct", "Sample"), {"error": "FORBIDDEN"}
            )
            self.assertEqual(await counts(), (0, 0, 1))
            row = (await call("create_work", job))["work_item"]
            self.assertEqual(row, (await call("create_work", job))["work_item"])
            work = {"work_id": row["id"]}
            row = (
                await call(
                    "assign_work",
                    dict(**work, employee="employee", expected_version=row["version"]),
                )
            )["work_item"]
            dispatch = dict(**work, expected_version=row["version"])
            self.assertEqual(await counts(), (1, 0, 1))

        async with session_as("reader"):
            await call("create_work", dict(job, key="denied"), "ADMIN_REQUIRED")
            await call("dispatch_work", dispatch, "ADMIN_REQUIRED")
        async with session_as("scoped"):
            await call("get_work", work, "DEPARTMENT_ACCESS_DENIED")
            await call("dispatch_work", dispatch, "DEPARTMENT_ACCESS_DENIED")

        # The harness supplies only a worker and its separate business-tool identity.
        runtime = self.f.runtime
        submit = runtime.submit

        async def execute(**request):
            self.assertEqual(request["goal"], job["goal"])
            run = await submit(**request)
            receipt = await save("employee", job["key"], request["goal"])
            self.assertEqual(
                receipt, await save("employee", job["key"], request["goal"])
            )
            runtime.blob = json.dumps(receipt).encode()
            runtime.state = "succeeded"
            return run

        runtime.submit = execute
        async with session_as():
            self.assertEqual(await counts(), (1, 0, 1))
            run = (await call("dispatch_work", dispatch))["work_item"]
            self.assertEqual(run, (await call("dispatch_work", dispatch))["work_item"])
            row = (
                await call(
                    "refresh_work", dict(**work, expected_version=run["version"])
                )
            )["work_item"]
            self.assertEqual(row["status"], "awaiting_review")
            self.assertEqual(await counts(), (1, 1, 2))
        artifact = dict(**work, round_number=1, artifact_id="result")
        async with session_as():
            detail = await call("get_work", work)
            self.assertEqual(detail["work_item"]["run_id"], run["run_id"])
            receipt = json.loads((await call("get_artifact", artifact))["text"])
            self.assertEqual(receipt, ledger["assigned"])
            self.assertEqual(receipt["actor"], "employee")
            self.assertEqual(await counts(), (1, 1, 2))
        async with session_as("scoped"):
            await call("get_artifact", artifact, "DEPARTMENT_ACCESS_DENIED")
        detail = await self.f.req("GET", "/work-items/" + row["id"])
        self.assertEqual(
            [
                e["details"]["actor"]
                for e in detail["events"]
                if e["kind"] == "application.dispatched"
            ],
            ["admin"],
        )
        self.assertEqual(len(runtime.requests), 1)
        if output := os.getenv("NON1_BUSINESS_TEST_OUTPUT"):

            def write_trace():
                with Path(output).open("x", encoding="utf-8") as stream:
                    json.dump(
                        {
                            "worker": "synthetic",
                            "business": "in-memory MCP",
                            "trace": trace,
                        },
                        stream,
                        indent=2,
                    )
                    stream.write("\n")

            await asyncio.to_thread(write_trace)
