import httpx
from support import Harness, sha


class EmployeeTests(Harness):
    async def test_create_bind_trial_publish(self):
        async with self.session() as session:
            tools = (await session.list_tools()).tools
            self.assertTrue(
                all(t.inputSchema["additionalProperties"] is False for t in tools)
            )
            catalog = await self.call("list_catalog")
            self.assertEqual(catalog["accounts"], ["trial"])
            create = dict(
                key="employee-1",
                name="A",
                template="assistant",
                account="trial",
                department_id=self.f.dep,
                template_version=catalog["templates"][0]["version"],
            )
            await self.call(
                "create_employee",
                dict(create, template_version="0" * 64),
                "TEMPLATE_VERSION_CONFLICT",
            )
            row = await self.call("create_employee", create)
            self.assertEqual(row, await self.call("create_employee", create))
            self.assertEqual(len((await self.call("list_catalog"))["employees"]), 2)
            await self.call(
                "create_employee", dict(create, name="B"), "IDEMPOTENCY_CONFLICT"
            )
            emp = dict(employee_id=row["id"])
            publish = dict(emp, expected_version=row["version"])
            await self.call("publish_employee", publish, "SUCCESSFUL_TRIAL_REQUIRED")
            sample = (await self.call("list_inputs", emp))["items"][0]["id"]
            trial = dict(
                emp, key="t1", sample=sample, work_type="review", goal="Review"
            )
            self.trial.state = "failed"
            run = await self.call("trial_employee", trial)
            self.assertEqual(run, await self.call("trial_employee", trial))
            self.assertEqual(
                (await self.call("get_trial", dict(emp, **run)))["state"], "failed"
            )
            await self.call("publish_employee", publish, "SUCCESSFUL_TRIAL_REQUIRED")
            self.trial.state = "succeeded"
            await self.call("trial_employee", dict(trial, key="t2"))
            await self.call("publish_employee", publish)
            self.assertEqual(
                (await self.call("get_employee", emp))["employee"]["state"], "active"
            )
            self.assertEqual(len(self.trial.runs), 2)
        async with self.session("reader"):
            await self.call("create_employee", create, "ADMIN_REQUIRED")
        async with self.session("scoped"):
            await self.call("get_employee", emp, "DEPARTMENT_ACCESS_DENIED")

    async def test_reject_overrides_and_wrong_identity(self):
        async with self.session():
            for key in ["token", "actor", "url", "confirmed"]:
                await self.call(
                    "list_catalog", {key: "client-admin"}, "INVALID_ARGUMENTS"
                )
            self.bindings["admin"]["actor"] = "reader"
            self.save()
            await self.call("list_catalog", error="IDENTITY_CHANGED")

    async def test_credential_failures(self):
        row = self.bindings["admin"]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app)
        ) as client:
            for update in (
                dict(enabled=False),
                dict(enabled=True, expires_at=0),
                dict(expires_at=9999999999, upstream_token_sha256="bad"),
                dict(
                    upstream_token_sha256=sha(
                        (self.f.path / "admin.token").read_bytes()
                    ),
                    token_sha256=sha((self.f.path / "admin.token").read_bytes()),
                ),
            ):
                row.update(update)
                self.save()
                token = (
                    "client-admin"
                    if "token_sha256" not in update
                    else (self.f.path / "admin.token").read_text()
                )
                r = await client.post(
                    "http://localhost:13188/mcp",
                    headers={"Authorization": "Bearer " + token},
                )
                self.assertEqual(r.status_code, 401)
