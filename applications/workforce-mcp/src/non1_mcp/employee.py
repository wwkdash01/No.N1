"""Employee actions use the existing authenticated /api/v1 routes."""

from .common import ID, VERSION, select, string, tool

KEY = dict(type="string", pattern="^[a-zA-Z0-9._-]{1,120}$")
EMP = dict(employee_id=ID)
TRIAL = dict(key=KEY, sample=ID, work_type=ID, goal=string(4000))

TOOLS = [
    tool(
        "non1_list_catalog",
        "List visible departments, members, jobs, templates and available accounts.",
        {},
        read=True,
    ),
    tool(
        "non1_create_employee",
        "Create and bind an employee to a listed account. Reuse key on replay.",
        dict(
            key=KEY,
            name=string(120),
            department_id=ID,
            template=ID,
            template_version=dict(type="string", pattern="^[a-f0-9]{64}$"),
            account=ID,
        ),
        dict(job_id=ID, owner_id=ID, draft_version=VERSION),
    ),
    tool(
        "non1_get_employee",
        "Read employee version and trial references.",
        EMP,
        read=True,
    ),
    tool(
        "non1_list_inputs",
        "List available input IDs for this employee.",
        EMP,
        read=True,
    ),
    tool(
        "non1_trial_employee",
        "Submit one trial for this employee.",
        dict(**EMP, **TRIAL),
    ),
    tool(
        "non1_get_trial", "Refresh an employee run observation.", dict(**EMP, run_id=ID)
    ),
    tool(
        "non1_publish_employee",
        "Publish the version after a successful trial.",
        dict(**EMP, expected_version=VERSION),
    ),
]


def employee(row):
    return select(row, "id name state version draft active")


async def execute(api, name, args):
    if name == "non1_list_catalog":
        state = api.state
        return dict(
            departments=[select(x, "id name can_manage") for x in state["departments"]],
            members=[select(x, "id name") for x in state["members"]],
            jobs=[select(x, "id name version") for x in state["jobs"] if x["active"]],
            accounts=state["accounts"],
            templates=[
                dict(
                    select(x, "id name version revision job_id"),
                    work_types=x["work_types"],
                )
                for x in state["templates"]
            ],
            employees=[employee(x) for x in state["employees"]],
        )
    if name == "non1_create_employee":
        return employee(await api.request("/employees", args))
    path = "/employees/" + args.pop("employee_id")
    if name == "non1_get_employee":
        data = await api.request(path)
        return dict(
            employee=employee(data["employee"]),
            trials=[
                select(x, "revision run_id observed_at")
                for x in data["requests"]
                if x["kind"] == "trial"
            ],
        )
    if name == "non1_list_inputs":
        return dict(
            items=[select(x, "id name") for x in await api.request(path + "/inputs")]
        )
    if name == "non1_trial_employee":
        return select(await api.request(path + "/trial", args), "run_id")
    if name == "non1_get_trial":
        return select(
            await api.request(path + "/runs/" + args["run_id"]), "id state version"
        )
    if name == "non1_publish_employee":
        return employee(await api.request(path + "/publish", args))
    raise ValueError
