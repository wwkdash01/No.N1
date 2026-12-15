"""Template catalog uses the deployed account without granting execution rights."""
import unittest
import httpx

import test_organization_setup as setup
import test_registry as fixtures
from dios_workforce.service import create_app


class TemplateProfileTests(unittest.IsolatedAsyncioTestCase):
    request = setup.OrganizationSetupTests.request
    asyncTearDown = setup.OrganizationSetupTests.asyncTearDown

    async def asyncSetUp(self):
        await setup.OrganizationSetupTests.asyncSetUp(self)
        await self.client.aclose()
        self.runtime = fixtures.Client()
        self.calls = []
        self.config.update(organization="Enterprise", accounts={"allowed": {}, "other": {}})
        self.config["operators"][0]["account_ids"] = ["allowed"]

        def factory(account):
            self.calls.append(account)
            return self.runtime

        app = create_app(self.config, client_factory=factory)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.path_profiles = "/template-profiles?account=allowed"
        self.payload = dict(id="reviewer", profile_account="allowed", definition=fixtures.sample())

    async def test_only_eligible_profiles_and_no_account_in_history(self):
        row, = await self.runtime.profiles()

        async def profiles():
            return [dict(row, private="hidden"), dict(row, id="no-grant"),
                    dict(row, id="invalid", profile_digest="missing")]

        self.runtime.profiles = profiles
        self.assertEqual(await self.request("GET", self.path_profiles),
                         [{"id": "review", "profile_digest": "a" * 64}])
        await self.request("POST", "/job-templates", self.payload)
        history = await self.request("GET", "/job-templates/reviewer")
        self.assertEqual(history["definition"], fixtures.sample())
        self.assertNotIn("profile_account", str(history))
        self.assertEqual(self.runtime.requests, [])

    async def test_roles_accounts_and_assigned_account_checked_before_lookup(self):
        for actor in ("reader", "scoped"):
            await self.request("GET", self.path_profiles, actor=actor, status=403)
            await self.request("POST", "/job-templates", self.payload, actor=actor, status=403)
        for account in ("unknown", "other"):
            await self.request("GET", "/template-profiles?account=" + account, status=403)
            await self.request("POST", "/job-templates", dict(self.payload, profile_account=account), status=403)
        self.assertEqual(self.calls, [])
        from dios_workforce.registry import Registry
        r = Registry(self.config["state_dir"])
        try:
            with r.db:
                r.db.execute("INSERT INTO non1_assignments VALUES (?,?,?,?)", ("employee", "dept", "", "allowed"))
        finally:
            r.close()
        await self.request("GET", self.path_profiles, status=409)
        self.assertEqual(self.calls, [])

    async def test_save_rechecks_digest_governance_and_permissions(self):
        await self.request("GET", self.path_profiles)
        self.runtime.fingerprint = "b" * 64
        error = await self.request("POST", "/job-templates", self.payload, status=409)
        self.assertEqual(error["error"], "PROFILE_VERSION_CONFLICT")
        self.assertEqual((await self.request("GET", "/state"))["templates"], [])
        self.runtime.fingerprint = "a" * 64
        saved = await self.request("POST", "/job-templates", self.payload)
        body = dict(definition=dict(fixtures.sample(), name="Changed"), expected_version=saved["version"],
                    profile_account="allowed")
        self.runtime.mode = "none"
        self.assertEqual(await self.request("GET", self.path_profiles), [])
        await self.request("PUT", "/job-templates/reviewer", body, status=409)
        self.runtime.mode = "e2ag"

        async def revoked():
            return dict(mode="principal", principal=fixtures.IDENTITY, profiles={"review": ["run.read"]})

        self.runtime.identity = revoked
        self.assertEqual(await self.request("GET", self.path_profiles), [])
        await self.request("PUT", "/job-templates/reviewer", body, status=409)
        self.assertEqual((await self.request("GET", "/job-templates/reviewer"))["revision"], 1)

    async def test_identity_contract_failure_and_offline_compatibility(self):
        async def unsupported():
            return {"interfaces": {}}

        self.runtime.runtime_contract = unsupported
        self.assertEqual(await self.request("GET", self.path_profiles), [])
        await self.request("POST", "/job-templates", self.payload, status=409)

        async def shared():
            return {"mode": "shared"}

        self.runtime.identity = shared
        await self.request("GET", self.path_profiles, status=409)
        await self.request("POST", "/job-templates", dict(id="legacy", definition=fixtures.sample()))

    async def test_lost_account_access_during_lookup_blocks_results_and_save(self):
        async def profiles():
            self.config["operators"][0]["account_ids"] = []
            return await fixtures.Client().profiles()

        self.runtime.profiles = profiles
        await self.request("GET", self.path_profiles, status=403)
        self.config["operators"][0]["account_ids"] = ["allowed"]
        await self.request("POST", "/job-templates", self.payload, status=403)
        self.assertEqual((await self.request("GET", "/state"))["templates"], [])

    async def test_incomplete_runtime_response_does_not_save_a_template(self):
        async def incomplete():
            return [{"id": "review", "profile_digest": "a" * 64}]

        self.runtime.profiles = incomplete
        await self.request("GET", self.path_profiles, status=409)
        await self.request("POST", "/job-templates", self.payload, status=409)
        self.assertEqual((await self.request("GET", "/state"))["templates"], [])
