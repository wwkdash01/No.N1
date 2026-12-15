"""Work API operations. A model cannot supply the authority to review."""

import time

from .common import ID, PAGE, VERSION, Denied, select, string, tool
from .employee import KEY

WORK = dict(work_id=ID)
CHANGE = dict(**WORK, expected_version=VERSION)
REWORK = dict(**CHANGE, key=KEY, goal=string(8000))
REVIEW = dict(
    **CHANGE,
    round_number=VERSION,
    decision=dict(type="string", enum=["accept", "reject"]),
    note=string(4000),
)

TOOLS = [
    tool(
        "non1_list_work",
        "List visible work without refreshing runs.",
        {},
        dict(**PAGE, q=string(500), status=ID, employee=ID, department_id=ID),
        read=True,
    ),
    tool(
        "non1_get_work",
        "Read work, rounds, decisions and verified artifact references.",
        WORK,
        read=True,
    ),
    tool(
        "non1_get_artifact",
        "Read verified UTF-8 result from the specified round.",
        dict(**WORK, round_number=VERSION, artifact_id=ID),
        read=True,
    ),
    tool(
        "non1_create_work",
        "Create manual-review work without dispatch.",
        dict(
            key=KEY,
            title=string(500),
            goal=string(8000),
            department_id=ID,
            work_type=ID,
            sample=ID,
        ),
        dict(due_at=string(64)),
    ),
    tool(
        "non1_assign_work",
        "Assign an employee without dispatch.",
        dict(**CHANGE, employee=ID),
    ),
    tool("non1_dispatch_work", "Explicitly dispatch assigned work.", CHANGE),
    tool("non1_refresh_work", "Refresh authoritative run status.", CHANGE),
    tool(
        "non1_confirm_work",
        "Apply only a separately authorized human decision for this exact round.",
        REVIEW,
    ),
    tool(
        "non1_rework_work", "Prepare a returned round for explicit redispatch.", REWORK
    ),
    tool(
        "non1_retry_work",
        "Prepare another round after verified failure. Dispatch separately.",
        REWORK,
    ),
]


def project(row):
    value = select(
        row,
        "id version employee employee_revision round_number run_id state status read_only round_goal",
    )
    value["specification"] = select(row["specification"], "title kind goal sample")
    value["decision"] = (
        select(row["decision"], "actor mode decision note") if row["decision"] else None
    )
    value["artifacts"] = [
        select(x, "id size digest")
        for x in (row["evidence"] or {}).get("artifacts", [])
    ]
    return value


async def confirm(api, path, args):
    # The trusted host can supply one short-lived human intent per binding.
    # This is never accepted from tools/call or request metadata.
    intent = api.row.get("review")
    actor = api.state["actor"]
    if not intent or intent.get("actor") != actor or intent.get("request") != args:
        raise Denied("HUMAN_DECISION_REQUIRED")
    detail = await api.request(path)
    row = detail["work_item"]
    if row["read_only"]:
        raise Denied("REVIEW_FORBIDDEN")

    def original(data):
        return next(
            (r for r in data["rounds"] if r["round_number"] == args["round_number"]),
            None,
        )

    def matches(r):
        return (
            r
            and r["version"] == args["expected_version"] + 1
            and r["decision"]
            == dict(
                mode="manual",
                actor=actor,
                decision=args["decision"],
                note=args["note"].strip(),
            )
        )

    previous = original(detail)
    if not matches(previous):
        if (
            row["round_number"] != args["round_number"]
            or row["version"] != args["expected_version"]
        ):
            raise Denied("STALE_REVIEW")
        if row["decision"] or row["status"] != "awaiting_review":
            raise Denied("REVIEW_NOT_PENDING")
        if not time.time() < intent["expires_at"] < float("inf"):
            raise Denied("REVIEW_EXPIRED")
        await api.request(
            path + "/confirm",
            {k: args[k] for k in ("expected_version", "decision", "note")},
        )
        detail = await api.request(path)
        if not matches(original(detail)):
            raise Denied("REVIEW_UNCONFIRMED")
    return detail


async def execute(api, name, args):
    base = "/work-items"
    if name == "non1_list_work":
        data = await api.request(base, params=args)
        return dict(
            select(data, "offset limit total"),
            items=[project(x) for x in data["items"]],
        )
    if name == "non1_create_work":
        data = await api.request(base, dict(args, completion="manual"))
    else:
        path = base + "/" + args["work_id"]
        if name == "non1_confirm_work":
            data = await confirm(api, path, args)
        elif name == "non1_get_work":
            data = await api.request(path)
        elif name == "non1_get_artifact":
            blob = await api.request(
                path + "/rounds/{round_number}/artifacts/{artifact_id}".format(**args),
                blob=True,
            )
            try:
                return dict(args, text=blob.decode("utf-8"))
            except UnicodeError:
                raise Denied("ARTIFACT_NOT_TEXT") from None
        else:
            action = name.removeprefix("non1_").removesuffix("_work")
            args.pop("work_id")
            data = await api.request(path + "/" + action, args)
    return dict(
        work_item=project(data["work_item"]),
        rounds=[project(x) for x in data["rounds"]],
    )
