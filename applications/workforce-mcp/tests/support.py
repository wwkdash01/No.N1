import hashlib
import json
import time
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import test_work_api as fixtures
from jsonschema import Draft202012Validator
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from non1_mcp.server import create_app


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Harness(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        f = self.f = fixtures.WorkApiTests()
        await f.asyncSetUp()
        self.addAsyncCleanup(f.asyncTearDown)
        f.config["accounts"]["trial"] = {"trial": True}
        f.config["templates"]["assistant"] = fixtures.fixtures.sample()
        f.runtime.blob = b'{"result":"ok"}'

        async def inputs():
            return [{"id": "first-item", "name": "Example"}]

        f.runtime.inputs = inputs
        self.trial = fixtures.Runtime()
        self.trial.owner.update(id="agent-b", subject="subject:b")
        self.trial.blob = f.runtime.blob
        self.trial.inputs = inputs
        app = fixtures.create_app(
            f.config,
            client_factory=lambda account: (
                self.trial if account.get("trial") else f.runtime
            ),
        )
        self.config = f.path / "bindings.json"
        self.bindings = {}
        for actor in ("admin", "reader", "scoped"):
            path = f.path / (actor + ".token")
            self.bindings[actor] = dict(
                actor=actor,
                enabled=True,
                expires_at=time.time() + 300,
                token_sha256=sha(("client-" + actor).encode()),
                upstream_token_file=str(path),
                upstream_token_sha256=sha(path.read_bytes()),
            )
        self.save()
        self.transport = httpx.ASGITransport(app=app)
        self.app = create_app(self.config, transport=self.transport)

    def save(self):
        self.config.write_text(
            json.dumps(
                dict(
                    version=1,
                    audience="non1-workforce",
                    upstream_url="http://localhost",
                    bindings=list(self.bindings.values()),
                )
            )
        )

    @asynccontextmanager
    async def session(self, actor="admin"):
        self.app = create_app(self.config, transport=self.transport)
        async with self.app.router.lifespan_context(self.app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                headers={"Authorization": "Bearer client-" + actor},
            ) as http:
                async with streamable_http_client(
                    "http://127.0.0.1:13188/mcp", http_client=http
                ) as (r, w, _):
                    async with ClientSession(r, w) as session:
                        await session.initialize()
                        self.session_client = session
                        yield session

    async def call(self, name, values=None, error=None):
        reply = await self.session_client.call_tool("non1_" + name, values or {})
        schema = json.loads(
            (Path(__file__).parents[1] / "result.schema.json").read_text()
        )
        Draft202012Validator(schema).validate(
            reply.model_dump(by_alias=True, exclude_none=True)
        )
        raw = reply.content[0].text
        self.assertNotIn("xxxxxx", raw)
        self.assertNotIn("client-admin", raw)
        self.assertEqual(reply.isError, bool(error), raw)
        data = json.loads(raw)
        self.assertEqual(reply.structuredContent, None if error else data)
        if error:
            self.assertEqual(data["error"], error)
        return data
