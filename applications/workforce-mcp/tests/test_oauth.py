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
        f.config.update(oidc=dict(issuer=self.issuer, public_url=self.origin,
                                  client_id="web", base_path="/workforce", client_secret_file=secret),
                        workforce_oauth=dict(clients=["test"], follow_clients=["test"],
                                             client_secret_file=secret))
        self.claims = dict(active=True, iss=self.issuer, sub="sub-admin", client_id="test",
                           scope="openid non1.read non1.write", aud=self.url, exp=time.time()+60)
        self.app = create_app(f.config, client_factory=lambda account: f.runtime)
        original = httpx.AsyncClient.post

        async def post(client, url, **kwargs):
            if url == self.issuer + "/protocol/openid-connect/token/introspect":
                self.assertEqual(kwargs["auth"][0], "https%3A%2F%2Fnon1.example%2Fworkforce%2Fmcp")
                if self.claims is None:
                    raise httpx.ConnectError("offline")
                return httpx.Response(200, json=self.claims, request=httpx.Request("POST",url))
            return await original(client,url,**kwargs)


        self.http = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app),base_url=self.origin))
        self.enterContext(patch.object(httpx.AsyncClient, "post", post))
        self.values = dict(key="demo", title="Review", goal="Review data", department_id=f.dep,
                           work_type="review", sample="first-item")

    async def connect(self, stack):
        self.http.headers["Authorization"] = "Bearer opaque-token"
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
        self.claims.update(sub="sub-admin",scope="openid non1.read")
        await self.call("create_work",self.values,"INSUFFICIENT_SCOPE")
        self.claims["scope"] += " non1.write"
        row = (await self.call("assign_work",dict(work_id=row["id"],employee="employee",
                                                  expected_version=row["version"])))["work_item"]
        args = dict(work_id=row["id"],expected_version=row["version"])
        await self.call("dispatch_work",args,"INSUFFICIENT_SCOPE")
        self.claims["scope"] += " non1.dispatch"
        await self.call("dispatch_work",args,"DISPATCH_GRANT_REQUIRED")
        self.assertFalse(self.f.runtime.runs)
