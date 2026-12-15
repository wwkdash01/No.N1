"""Authenticated access to the workforce API, without client-selected routing."""

import json
import re
from urllib.parse import urlsplit

import httpx

from . import employee, help, work
from .common import Denied

TOOLS = employee.TOOLS + work.TOOLS + help.TOOLS


class Workforce:
    def __init__(self, client, row, check):
        self.client, self.row, self.check = client, row, check

    async def request(self, path, body=None, *, params=None, blob=False):
        self.check()
        async with self.client.stream(
            "GET" if body is None else "POST", path, params=params, json=body
        ) as response:
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > 2 * 1024 * 1024:
                    raise Denied("UPSTREAM_TOO_LARGE")
            if not response.is_success:
                try:
                    error = json.loads(data).get("error", "")
                except (ValueError, AttributeError):
                    error = ""
                code = (
                    error
                    if re.fullmatch("[A-Z][A-Z0-9_]{1,79}", error)
                    else "REQUEST_DENIED"
                )
                raise Denied(code, response.status_code)
            if blob:
                return bytes(data)
            return json.loads(data)


async def execute(binding, name, args, check, transport):
    url, row, token = binding
    u = urlsplit(url)
    if (
        (
            u.scheme != "https"
            and not (
                u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
            )
        )
        or not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise Denied("INVALID_ENDPOINT")
    async with httpx.AsyncClient(
        base_url=url.rstrip("/") + "/api/v1/",
        transport=transport,
        headers={"Authorization": "Bearer " + token} if token else {},
        trust_env=False,
        follow_redirects=False,
        timeout=15,
    ) as client:
        api = Workforce(client, row, check)
        api.state = await api.request("/state")
        if not row["actor"] or api.state["actor"] != row["actor"]:
            raise Denied("IDENTITY_CHANGED")
        if name in {t.name for t in help.TOOLS}:
            return await help.execute(api, name, args)
        if name in {t.name for t in work.TOOLS}:
            return await work.execute(api, name, args)
        return await employee.execute(api, name, args)
