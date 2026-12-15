"""Work-bound assistance. Independent tool decisions are outside this surface."""

import hashlib
import json
import time

from .common import ID, PAGE, VERSION, Denied, select, string, tool
from .employee import KEY
from .work import CHANGE, WORK, project

TOOLS = [
    tool(
        "non1_list_questions",
        "Read visible questions and observed continuation status.",
        {},
        dict(
            **WORK,
            **PAGE,
            status={"type": "string", "enum": ["open", "answered", "all"]},
        ),
        read=True,
    ),
    tool(
        "non1_reply_question",
        "Relay the exact answer authorized by this human. Check progress separately.",
        dict(
            **CHANGE, question_id=ID, round_number=VERSION, key=KEY, answer=string(4000)
        ),
    ),
    tool(
        "non1_get_interventions",
        "Read takeover history and recorded approval facts.",
        WORK,
        read=True,
    ),
    tool(
        "non1_takeover_work",
        "Request takeover. Wait for the previous run to stop.",
        dict(**CHANGE, key=KEY, reason=string(4000)),
    ),
    tool(
        "non1_reconcile_takeover",
        "Check the previous run before accepting control.",
        CHANGE,
    ),
    tool(
        "non1_handback_work",
        "Return control to the employee. Dispatch the new round separately.",
        dict(**CHANGE, key=KEY, note=string(4000), goal=string(8000)),
    ),
    tool(
        "non1_refresh_approvals",
        "Observe tool approval facts without deciding.",
        CHANGE,
        {"round_number": VERSION, "invocation_id": ID},
    ),
]

PATHS = {
    "non1_get_interventions": "interventions",
    "non1_takeover_work": "takeover",
    "non1_reconcile_takeover": "takeover/reconcile",
    "non1_handback_work": "handback",
    "non1_refresh_approvals": "approvals/refresh",
}


async def execute(api, name, args):
    if name == "non1_list_questions":
        return await api.request("/questions", params=args)
    body = dict(args)
    path = "/work-items/" + body.pop("work_id") + "/"
    if name == "non1_reply_question":
        intent = api.row.get("reply") or {}
        raw = json.dumps(
            args, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
        if (
            intent.get("actor") != api.state["actor"]
            or not time.time() < intent.get("expires_at", 0) < float("inf")
            or intent.get("request_sha256") != hashlib.sha256(raw).hexdigest()
        ):
            raise Denied("HUMAN_REPLY_REQUIRED")
        return await api.request(
            path + "questions/" + body.pop("question_id") + "/reply", body
        )
    data = await api.request(path + PATHS[name], body or None)
    return {
        "work_item": project(data["work_item"]),
        "takeovers": [
            dict(
                **select(t, "round_number status run_state"),
                request=select(t["request"], "operator reason"),
            )
            for t in data["takeovers"]
        ],
        "approvals": [
            select(
                t,
                "round_number observed_at id run_id tool_id state approval_state approver approval_reason expires_at expired version",
            )
            for t in data["approvals"]
        ],
        "approval_observations": [
            select(t, "round_number observed_at state partial")
            for t in data["approval_observations"]
        ],
    }
