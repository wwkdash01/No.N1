"""OAuth protected resource hosted inside the workforce ASGI service."""
import hmac
import time
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from dios_workforce.registry import RegistryError, check
from dios_workforce.cli import load
from . import work
from .api import execute
from .common import Denied, result
from .server import NAME, VALIDATORS

READ = {"non1.read"}
SCOPES = sorted(READ | {"non1.write", "non1.dispatch"})
TOOLS = {t.name: t for t in work.TOOLS if t.annotations.readOnlyHint or t.name in {
    "non1_create_work", "non1_assign_work", "non1_dispatch_work"
}}


class Unavailable(Exception):
    pass


class Resource:
    def __init__(self, oidc, config):
        self.oidc = oidc
        self.url = oidc.public_url + oidc.base_path + "/mcp"
        self.metadata = "/.well-known/oauth-protected-resource" + oidc.base_path + "/mcp"
        self.clients = config["clients"]
        self.follow = config.get("follow_clients", [])
        check(isinstance(self.clients, list) and self.clients and
              all(isinstance(c, str) and c for c in self.clients) and
              isinstance(self.follow, list) and set(self.follow) <= set(self.clients),
              "INVALID_MCP_CLIENTS")
        self.endpoint = config["endpoint"]
        oidc.validate_url(self.endpoint)
        self.client_id = config["client_id"]
        check(isinstance(self.client_id, str) and self.client_id.strip()
              and ":" not in self.client_id, "INVALID_RESOURCE_CLIENT")
        if self.follow:
            self.gateway = config["follow_secret_file"]
            check(len(load(self.gateway, private=True).strip()) >= 32, "INVALID_GATEWAY_SECRET")
        self.secret = config["client_secret_file"]
        check(load(self.secret, private=True).strip(), "MCP_SECRET_REQUIRED")

    def trusted_gateway(self, client, proofs):
        if client not in self.follow or len(proofs) != 1:
            return False
        try:
            secret = load(self.gateway, private=True).strip()
        except (OSError, RegistryError):
            return False
        return len(secret) >= 32 and hmac.compare_digest(proofs[0].encode(), secret)

    async def inspect(self, token):
        try:
            secret = load(self.secret, private=True).decode().strip()
            if not secret:
                raise Unavailable
            async with httpx.AsyncClient(trust_env=False, timeout=4) as client:
                response = await client.post(
                    self.endpoint,
                    auth=(self.client_id, secret), data={"token": token},
                )
                doc = response.raise_for_status().json()
                if not isinstance(doc, dict):
                    raise Unavailable
        except (httpx.HTTPError, ValueError, OSError, RegistryError):
            raise Unavailable from None
        audience = doc.get("aud")
        client = doc.get("client_id")
        expiry = doc.get("exp")
        sub = doc.get("sub")
        if doc.get("active") is False:
            raise Denied("INVALID_TOKEN", 401)
        if not (doc.get("active") is True and isinstance(doc.get("iss"), str)
                and isinstance(audience, (str, list)) and isinstance(client, str)
                and isinstance(sub, str) and sub.strip() and type(expiry) in (int, float)
                and isinstance(doc.get("scope"), str)):
            raise Unavailable
        if not (doc["iss"] == self.oidc.issuer
                and (audience == self.url or audience == [self.url])
                and time.time() < expiry < float("inf") and client in self.clients
                and doc.get("token_type", "Bearer") == "Bearer"
                and doc.get("azp", client) == client):
            raise Denied("INVALID_TOKEN", 401)
        operator = self.oidc.operator(sub)
        if not operator:
            raise Denied("ACCOUNT_NOT_AUTHORIZED", 403)
        scopes = set(doc["scope"].split())
        if not READ <= scopes:
            raise Denied("INSUFFICIENT_SCOPE", 403)
        return operator["id"], sub, client, scopes

    async def discovery(self, request):
        return JSONResponse(dict(resource=self.url, authorization_servers=[self.oidc.issuer],
                                 scopes_supported=SCOPES, bearer_methods_supported=["header"]))


def install(app, oidc, config, follow):
    resource = Resource(oidc, config)
    server = Server(NAME, version="0.1.0")

    @server.list_tools()
    async def tools():
        return list(TOOLS.values())

    @server.call_tool(validate_input=False)
    async def call(name, arguments):
        try:
            if name not in TOOLS or not VALIDATORS[name].is_valid(arguments):
                raise Denied("INVALID_ARGUMENTS")
            request = server.request_context.request
            token, identity = request.scope["workforce_oauth"]
            actor, sub, client, scopes = identity
            if not TOOLS[name].annotations.readOnlyHint:
                required = "non1.dispatch" if name == "non1_dispatch_work" else "non1.write"
                if required not in scopes:
                    raise Denied("INSUFFICIENT_SCOPE", 403)
            pages = request.headers.getlist("x-workbench-page-call")
            proofs = request.headers.getlist("x-workbench-gateway-secret")
            if pages and (len(pages) != 1 or not resource.trusted_gateway(client, proofs)):
                raise Denied("INVALID_PAGE_CALL")
            item = None

            async def domain(scope, receive, send):
                if await resource.inspect(token) != identity:
                    raise Denied("IDENTITY_CHANGED")
                scope["workforce_delegate"] = (oidc, sub, actor)
                if item and scope["method"] == "POST":
                    scope["workforce_guard"] = lambda: follow.guard(item)
                await app(scope, receive, send)

            binding = (oidc.public_url, {"actor": actor}, None)
            async def submit(intent):
                nonlocal item
                item = intent
                return await execute(binding, name, dict(arguments), lambda: None,
                                     httpx.ASGITransport(app=domain))

            if pages:
                data = await follow.run(pages[0],identity,name,arguments,submit,
                                        request.scope["workforce_deadline"])
            else:
                data = await submit(None)
            return result(data)
        except Denied as exc:
            return result(exc.data, True)
        except Unavailable:
            return result({"error": "IDENTITY_UNAVAILABLE"}, True)
        except Exception:
            return result({"error": "UPSTREAM_UNCONFIRMED"}, True)

    manager = StreamableHTTPSessionManager(
        server, stateless=True, json_response=True, max_request_body_size=65536,
        security_settings=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[urlsplit(resource.url).netloc], allowed_origins=[]),
    )

    class Endpoint:
        async def __call__(self, scope, receive, send):
            try:
                scope["workforce_deadline"] = time.monotonic() + 12
                (header,) = Request(scope).headers.getlist("authorization")
                scheme, token = header.split()
                if scheme.lower() != "bearer":
                    raise ValueError
                scope["workforce_oauth"] = token, await resource.inspect(token)
            except (ValueError, Denied, Unavailable) as exc:
                code = 503 if isinstance(exc, Unavailable) else (
                    exc.data["status"] if isinstance(exc, Denied) else 401)
                error = {401: "invalid_token", 403: "insufficient_scope",
                         503: "temporarily_unavailable"}[code]
                headers = {"Cache-Control": "no-store"}
                if code != 503:
                    headers["WWW-Authenticate"] = (
                        f'Bearer resource_metadata="{oidc.public_url}{resource.metadata}", '
                        f'scope="non1.read", error="{error}"')
                return await JSONResponse({"error": error}, code, headers)(scope, receive, send)
            await manager.handle_request(scope, receive, send)

    previous = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with previous(application) as state, manager.run():
            yield state

    app.router.lifespan_context = lifespan
    app.router.routes.extend([Route(resource.metadata, resource.discovery),
                              Route("/mcp", Endpoint(), methods=["GET", "POST", "DELETE"])])
