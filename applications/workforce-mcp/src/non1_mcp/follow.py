"""Single-process page rendezvous. Only the original MCP task can issue the POST."""
import asyncio
import re
import secrets
import time
from dataclasses import dataclass, field

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from dios_workforce.access import AccessDenied
from dios_workforce.registry import RegistryError, digest, encoded
from dios_workforce.work_api import Board, Bind, Create
from .common import Denied

PAGE = re.compile(r"[A-Za-z0-9_-]{16,96}")


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ticket: str
    values: dict | None


@dataclass
class Intent:
    actor: str
    values: dict
    expires: float
    ticket: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    stream: object = None
    cookie: str = ""
    accepted: bool = False
    error: str = ""
    completed: bool = False
    work_id: str = ""


def normalize(name, args):
    if name == "non1_create_work":
        return Create(**args, completion="manual").model_dump(exclude_none=True)
    return dict(work_id=args["work_id"], **Bind(**{k:v for k,v in args.items() if k!="work_id"}).model_dump())


class Follow:
    def __init__(self, app, oidc, actor, state, caller):
        self.oidc, self.actor, self.state, self.caller = oidc, actor, state, caller
        self.pending = {}
        app.add_api_route("/api/v1/work-events", self.events, methods=["GET"])
        app.add_api_route("/api/v1/work-events/{page}", self.ack, methods=["POST"])
        app.add_api_route("/api/v1/work-events/{page}", self.lookup, methods=["GET"])

    async def principal(self, request):
        cookie = request.cookies.get(self.oidc.cookie)
        if not cookie or request.headers.get("authorization"):
            raise HTTPException(401, "BROWSER_SESSION_REQUIRED")
        return await self.actor(request), cookie

    async def lookup(self, request: Request, page: str):
        who, _ = await self.principal(request)
        async with self.state(who) as (r,o,a):
            self.ledger(r.db)
            row = r.db.execute("SELECT * FROM non1_follow_receipts WHERE id=? AND actor=?",
                               (digest(page),who)).fetchone()
            if not row:
                raise HTTPException(404,"UNKNOWN_PAGE_CALL")
            if not row["confirmed"]:
                return {"status":"unconfirmed"}
            work = Board(r,o,a).get(row["work_id"])
            return dict(status="committed",work_id=work["id"],version=row["confirmed"])

    @staticmethod
    def ledger(db):
        db.execute("""CREATE TABLE IF NOT EXISTS non1_follow_receipts(
            id TEXT PRIMARY KEY, actor TEXT NOT NULL, work_id TEXT NOT NULL, confirmed INTEGER)""")

    async def events(self, request: Request, page: str = ""):
        if page and not PAGE.fullmatch(page):
            raise HTTPException(400, "INVALID_PAGE")
        who, cookie = await self.principal(request)
        stream = object()

        async def generate():
            seen = None
            expires = time.monotonic()+25
            current = None
            try:
                while True:
                    if page and not current and time.monotonic() >= expires:
                        yield "event: denied\ndata: {}\n\n"
                        return
                    item = self.pending.get(page)
                    if item and item.actor == who and item.stream is None:
                        if await self.principal(request) != (who,cookie):
                            return
                        self.precheck_time(item)
                        if item.completed:
                            return
                        async with self.state(self.caller(who,True)) as (r,o,a):
                            self.check(Board(r,o,a),item.values)
                        if item.stream is not None:
                            return
                        current = item
                        item.stream, item.cookie = stream,cookie
                        yield "event: intent\ndata: " + encoded(dict(ticket=item.ticket,values=item.values)) + "\n\n"
                    if current and current.completed:
                        yield "event: receipt\ndata: " + encoded(dict(work_id=current.work_id)) + "\n\n"
                        return
                    if not page:
                        if await self.principal(request) != (who,cookie):
                            return
                        async with self.state(who) as (r,o,a):
                            board = Board(r,o,a)
                            revision = digest([tuple(row) for row in r.db.execute(
                                "SELECT id,version FROM work_items ORDER BY id")
                                if board.visible(board.work.get(row[0]))])
                        if seen != revision:
                            yield "event: change\ndata: {}\n\n"
                            seen = revision
                    yield ": alive\n\n"
                    await asyncio.sleep(0.15 if page else 3)
            except (HTTPException, AccessDenied, RegistryError, Denied):
                yield "event: denied\ndata: {}\n\n"
            finally:
                if current and not current.completed:
                    current.error = "PAGE_DISCONNECTED"
                    current.ready.set()

        return StreamingResponse(generate(), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering":"no","Cache-Control":"no-store"})

    async def ack(self, request: Request, page: str, body: Receipt):
        who,cookie = await self.principal(request)
        item = self.pending.get(page)
        if not (item and item.actor == who and item.cookie == cookie and item.ticket == body.ticket
                and not item.ready.is_set() and time.monotonic() < item.expires):
            raise HTTPException(409,"INVALID_PAGE_RECEIPT")
        if body.values is None or encoded(body.values) != encoded(item.values):
            item.error = "PAGE_VALUE_CONFLICT"
            item.ready.set()
            raise HTTPException(409,item.error)
        item.accepted = True
        item.ready.set()
        return {"accepted":True}

    @staticmethod
    def precheck_time(item):
        if item.error or time.monotonic() >= item.expires:
            raise Denied(item.error or "PAGE_TIMEOUT")

    def guard(self,item):
        self.precheck_time(item)
        session = self.oidc.store.get(item.cookie,"session")
        if not item.accepted or not session or session["actor"] != item.actor or session["idle_expires_at"] <= time.time():
            raise Denied("PAGE_SESSION_CHANGED")

    @staticmethod
    def check(board, values):
        if "work_id" in values:
            work = board.get(values["work_id"],True)
            if work["version"] != values["expected_version"]:
                raise Denied("WORK_ITEM_VERSION_CONFLICT")
            board.access.require_employee(board.o,values["employee"])
            if board.o.eligible(values["employee"])["department_id"] != board.metadata(work["id"])["department_id"]:
                raise Denied("WORK_DEPARTMENT_MISMATCH")
        else:
            board.access.require_department(values["department_id"])
            board.o.active("departments", values["department_id"])

    async def run(self, page, identity, name, args, submit, deadline):
        if not PAGE.fullmatch(page) or name not in ("non1_create_work","non1_assign_work"):
            raise Denied("INVALID_PAGE_CALL")
        actor, sub, client, _ = identity
        values = normalize(name,args)
        work_id = values.get("work_id") or "work-"+digest([actor,values["key"]])[:32]
        item = Intent(actor,values,deadline)
        try:
            async with self.state(self.caller(actor,True)) as (r,o,a):
                board = Board(r,o,a)
                self.check(board,values)
                with r.db:
                    r.db.execute("CREATE TABLE IF NOT EXISTS non1_page_calls(id TEXT PRIMARY KEY, intent TEXT, created REAL)")
                    added = r.db.execute("INSERT OR IGNORE INTO non1_page_calls VALUES(?,?,?)",
                                         (digest(page),digest([actor,sub,client,name,values]),time.time()))
                    if not added.rowcount:
                        raise Denied("PAGE_CALL_ALREADY_USED")
                    self.ledger(r.db)
                    r.db.execute("INSERT INTO non1_follow_receipts VALUES(?,?,?,NULL)",
                                 (digest(page),actor,work_id))
        except (AccessDenied, RegistryError) as exc:
            raise Denied(str(exc)) from None
        self.pending[page] = item
        try:
            async with asyncio.timeout_at(deadline):
                await item.ready.wait()
                self.guard(item)
                data = await submit(item)
                async with self.state(self.caller(actor,False)) as (r,o,a):
                    with r.db:
                        r.db.execute("UPDATE non1_follow_receipts SET confirmed=? WHERE id=?",
                                     (data["work_item"]["version"],digest(page)))
                item.work_id = data["work_item"]["id"]
                return data
        except TimeoutError:
            raise Denied("PAGE_TIMEOUT") from None
        finally:
            item.completed = True
            self.pending.pop(page,None)
