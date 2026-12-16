from contextlib import AsyncExitStack
import time
from unittest.mock import patch

import httpx
from mcp.client.streamable_http import streamable_http_client
from mcp import ClientSession
from dios_workforce.service import create_app
from support import Harness


class OAuthTests(Harness):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        f = self.f
        secret = str(f.path / "admin.token")
        self.origin = "https://non1.example"
        self.issuer = "https://login.example/realms/test"
        self.url = self.origin + "/workforce/mcp"
        for operator in f.config["operators"]:
            operator["oidc_subject"] = "sub-" + operator["id"]
        gateway = f.path / "gateway"
        gateway.write_text("g"*40)
        gateway.chmod(0o600)
        f.config.update(oidc=dict(issuer=self.issuer, public_url=self.origin,
                                  client_id="web", base_path="/workforce", client_secret_file=secret),
                        workforce_oauth=dict(endpoint=self.issuer+"/oauth/introspect", client_id="non1",
                                             follow_secret_file=str(gateway), clients=["test"], follow_clients=["test"],
                                             client_secret_file=secret))
        self.claims = dict(active=True, iss=self.issuer, sub="sub-admin", client_id="test",
                           scope="non1.read non1.write", aud=self.url, exp=time.time()+60)
        self.app = create_app(f.config, client_factory=lambda account: f.runtime)
        original = httpx.AsyncClient.post

        async def post(client, url, **kwargs):
            if url == self.issuer + "/oauth/introspect":
                self.assertEqual(kwargs["auth"][0], "non1")
                if self.claims is None:
                    raise httpx.ConnectError("offline")
                return httpx.Response(200, json=self.claims, request=httpx.Request("POST",url))
            return await original(client,url,**kwargs)


        self.http = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app),base_url=self.origin))
        self.enterContext(patch.object(httpx.AsyncClient, "post", post))
        self.values = dict(key="demo", title="Review", goal="Review data", department_id=f.dep,
                           work_type="review", sample="first-item")

    async def connect(self, stack, token="opaque-token"):
        self.http.headers["Authorization"] = "Bearer "+token
        r,w,_ = await stack.enter_async_context(streamable_http_client(self.origin+"/mcp",http_client=self.http))
        self.session_client = await stack.enter_async_context(ClientSession(r,w))
        await self.session_client.initialize()

    async def test_challenge(self):
        r = await self.http.post("/mcp")
        self.assertEqual(r.status_code,401)
        path = "/.well-known/oauth-protected-resource/workforce/mcp"
        self.assertIn(self.origin+path,r.headers["www-authenticate"])
        self.assertEqual((await self.http.get(path)).json()["resource"],self.url)
        self.http.headers["Authorization"] = "Bearer opaque-token"
        initial = self.claims
        for change,code in [({"active":False},401),({"aud":"other"},401),({"iss":"other"},401),
                            ({"exp":0},401),({"client_id":"other"},401),({"sub":"unknown"},403),
                            ({"scope":"openid"},403),(None,503)]:
            self.claims = dict(initial, **change) if change else None
            self.assertEqual((await self.http.post("/mcp")).status_code,code)

    async def test_ambiguous_audience_and_missing_claims(self):
        self.http.headers["Authorization"] = "Bearer header.payload.signature"
        self.claims["aud"] = [self.url, "https://other.example/mcp"]
        self.assertEqual((await self.http.post("/mcp")).status_code, 401)
        self.claims.pop("aud")
        self.assertEqual((await self.http.post("/mcp")).status_code, 503)

    async def test_public_client_cannot_follow(self):
        async with self.app.router.lifespan_context(self.app), AsyncExitStack() as stack:
            await self.connect(stack)
            self.http.headers["x-workbench-page-call"] = "unique-page-call-1"
            await self.call("create_work", self.values, "INVALID_PAGE_CALL")
            self.http.headers["x-workbench-gateway-secret"] = "wrong"
            await self.call("create_work", self.values, "INVALID_PAGE_CALL")
            (self.f.path / "gateway").write_text("")
            self.http.headers["x-workbench-gateway-secret"] = ""
            await self.call("create_work", self.values, "INVALID_PAGE_CALL")
            del self.http.headers["x-workbench-page-call"]
            self.assertEqual((await self.call("list_work"))["total"], 0)

    async def test_identity_changes_before_commit(self):
        from non1_mcp.oauth import execute

        async def switch(*args):
            self.claims["sub"] = "sub-reader"
            return await execute(*args)

        async with self.app.router.lifespan_context(self.app), AsyncExitStack() as stack:
            await self.connect(stack)
            with patch("non1_mcp.oauth.execute", switch):
                await self.call("create_work", self.values, "IDENTITY_CHANGED")
            self.assertEqual((await self.call("list_work"))["total"], 0)

    async def test_work(self):
        async with self.app.router.lifespan_context(self.app), AsyncExitStack() as stack:
            await self.connect(stack)
            await self.check_work()

    async def check_work(self):
        row = (await self.call("create_work",self.values))["work_item"]
        self.claims["sub"] = "sub-scoped"
        await self.call("get_work",{"work_id":row["id"]},"DEPARTMENT_ACCESS_DENIED")
        self.claims["sub"] = "sub-reader"
        await self.call("create_work",self.values,"ADMIN_REQUIRED")
        self.claims.update(sub="sub-admin",scope="non1.read")
        await self.call("create_work",self.values,"INSUFFICIENT_SCOPE")
        self.claims["scope"] += " non1.write"
        row = (await self.call("assign_work",dict(work_id=row["id"],employee="employee",
                                                  expected_version=row["version"])))["work_item"]
        args = dict(work_id=row["id"],expected_version=row["version"])
        await self.call("dispatch_work",args,"INSUFFICIENT_SCOPE")
        self.claims["scope"] += " non1.dispatch"
        await self.call("dispatch_work",args,"DISPATCH_GRANT_REQUIRED")
        self.assertFalse(self.f.runtime.runs)

    async def test_follow(self):
        import asyncio
        import json
        from starlette.requests import Request

        handler = next(r.endpoint for r in self.app.routes if getattr(r,"path",None)=="/api/v1/work-events")
        broker = handler.__self__
        login = broker.oidc
        cookie = login.store.put("session",dict(actor="admin",idle_expires_at=time.time()+60),time.time()+60)
        async def authenticate(request):
            return self.f.config["operators"][0],{}
        self.enterContext(patch.object(login,"authenticate",authenticate))
        headers = {"cookie":"non1_session="+cookie}
        request = Request({"type":"http","method":"GET","headers":[(b"cookie",headers["cookie"].encode())]})
        async with self.app.router.lifespan_context(self.app), AsyncExitStack() as stack:
            await self.connect(stack)
            browser = await stack.enter_async_context(httpx.AsyncClient(
                base_url=self.origin,transport=httpx.ASGITransport(app=self.app),headers=headers))
            self.http.headers["x-workbench-gateway-secret"] = "g"*40
            for i,mode in enumerate(("changed","disconnect","revoked","create","assign")):
                page = "unique-page-call-"+str(i)
                self.http.headers["x-workbench-page-call"] = page
                endpoint = "/api/v1/work-events/"+page
                stream = (await handler(request,page)).body_iterator
                if i%2:
                    self.assertIn("alive",await anext(stream))
                name = "assign_work" if mode=="assign" else "create_work"
                args = (dict(employee="employee",work_id=row["id"],expected_version=row["version"])
                        if mode=="assign" else self.values)
                expected = {"changed":"PAGE_VALUE_CONFLICT","disconnect":"PAGE_DISCONNECTED",
                            "revoked":"INVALID_TOKEN"}.get(mode)
                task = asyncio.create_task(self.call(name,args,expected))
                async with asyncio.timeout(3):
                    while True:
                        event = await anext(stream)
                        if "event: intent" in event:
                            break
                body = json.loads(event.split("data: ")[1])
                bad = await browser.post(endpoint,json=dict(body,ticket="wrong"))
                self.assertEqual(bad.status_code,409)
                if mode=="disconnect":
                    await stream.aclose()
                else:
                    if mode=="changed":
                        body["values"]["title"]="edited"
                    if mode=="revoked":
                        self.claims["active"]=False
                    res = await browser.post(endpoint,json=body)
                    self.assertEqual(res.status_code,409 if mode=="changed" else 200)
                    self.assertEqual((await browser.post(endpoint,json=body)).status_code,409)
                result = await task
                await stream.aclose()
                self.claims["active"]=True
                receipt = (await browser.get(endpoint)).json()
                self.assertEqual(receipt["status"], "unconfirmed" if expected else "committed")
                if not expected:
                    row = result["work_item"]
                    self.assertEqual(receipt["work_id"],row["id"])
                    if mode=="create":
                        await self.call(name,args,"PAGE_CALL_ALREADY_USED")
                self.http.headers.pop("x-workbench-page-call")
                self.assertEqual((await self.call("list_work"))["total"],0 if expected else 1)
            self.assertEqual(row["employee"],"employee")
            self.assertFalse(self.f.runtime.runs)

    async def test_timeout_and_cancellation_are_not_direct_writes(self):
        import asyncio
        from non1_mcp.common import Denied
        from unittest.mock import AsyncMock
        broker = next(r.endpoint.__self__ for r in self.app.routes if getattr(r,"path",None)=="/api/v1/work-events")
        submit = AsyncMock()
        async def run(page,seconds):
            return await broker.run(page,("admin","sub-admin","test",set()),"non1_create_work",
                                    self.values,submit,time.monotonic()+seconds)
        with self.assertRaises(Denied) as timeout:
            await run("timeout-page-call",0.03)
        self.assertEqual(timeout.exception.data["error"],"PAGE_TIMEOUT")
        task = asyncio.create_task(run("cancelled-page-call",12))
        await asyncio.sleep(0.02)
        self.assertIn("cancelled-page-call",broker.pending)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertFalse(broker.pending)
        submit.assert_not_awaited()
