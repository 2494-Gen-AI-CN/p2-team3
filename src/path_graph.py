"""The picture behind the "Path:" link: the workflow graph with one request's path highlighted.

Nodes and edges are read from the compiled graph, so the picture cannot drift from the code.
"""

from collections import Counter
from functools import cache

from langgraph.graph import END, START

from src.graph import build_graph

# What sends a request down each branch. Edges without a condition have no label.
EDGE_LABELS = {
    ("mask_and_triage", "curriculum_qa"): "question",
    ("mask_and_triage", "ops_worker"): "ops request",
    ("mask_and_triage", "escalate_to_trainer"): "needs a person",
    ("mask_and_triage", "fixed_reply"): "out of scope or\nmissing details",
    ("mask_and_triage", "handle_failure"): "error",
    ("curriculum_qa", "handle_failure"): "error",
    ("ops_worker", "handle_failure"): "error",
    ("policy_reviewer", "handle_failure"): "error",
    ("policy_reviewer", "ops_worker"): "rejected, retry",
    ("policy_reviewer", "escalate_to_trainer"): "retries used up",
    ("policy_reviewer", "human_approval_gate"): "eligible action",
    ("policy_reviewer", "finalize"): "nothing to run",
    ("human_approval_gate", "execute_simulated_action"): "approve",
    ("human_approval_gate", "finalize"): "reject",
    ("execute_simulated_action", "handle_failure"): "error",
}

COLORS = {
    "light": {"on": "#1d4ed8", "on_text": "#ffffff", "wait": "#b45309", "off": "#c3c8d0", "off_text": "#6b7280"},
    "dark": {"on": "#60a5fa", "on_text": "#0b1220", "wait": "#fbbf24", "off": "#4b5563", "off_text": "#9ca3af"},
}


@cache
def workflow_edges() -> tuple[tuple[str, str], ...]:
    return tuple((e.source, e.target) for e in build_graph().get_graph().edges)


def path_steps(visited: list[str], paused: bool = False) -> list[str]:
    """Every node on the path in order, with START, END and the gate a paused request waits at."""
    steps = [START, *visited]
    if paused:  # the gate records its visit only after the trainer answers
        steps.append("human_approval_gate")
    elif visited and visited[-1] == "finalize":
        steps.append(END)
    return steps


def path_dot(visited: list[str], paused: bool = False, theme: str = "light") -> str:
    """Graphviz source for the whole workflow, with the edges and nodes this request used in color."""
    c = COLORS[theme]
    steps = path_steps(visited, paused)
    taken = Counter(zip(steps, steps[1:]))
    edges = workflow_edges()
    lines = [
        "digraph {",
        "bgcolor=transparent; rankdir=TB; nodesep=0.3; ranksep=0.4;",
        'node [shape=box, style="rounded,filled", fontname="sans-serif", fontsize=13, height=0.4];',
        'edge [fontname="sans-serif", fontsize=11, arrowsize=0.7];',
    ]
    for name in dict.fromkeys(n for edge in edges for n in edge):
        label = {START: "START", END: "END"}.get(name, name)
        if paused and name == steps[-1]:
            style = f'color="{c["wait"]}", fontcolor="{c["wait"]}", fillcolor=transparent, penwidth=2.5'
            label += "\\nwaiting for the trainer"
        elif name in steps:
            style = f'color="{c["on"]}", fontcolor="{c["on_text"]}", fillcolor="{c["on"]}"'
        else:
            style = f'color="{c["off"]}", fontcolor="{c["off_text"]}", fillcolor=transparent'
        lines.append(f'"{name}" [label="{label}", {style}];')
    for edge in edges:
        label = EDGE_LABELS.get(edge, "").replace("\n", "\\n")
        if times := taken[edge]:
            label += f" (×{times})" if times > 1 else ""
            style = f'color="{c["on"]}", fontcolor="{c["on"]}", penwidth=3'
        else:
            style = f'color="{c["off"]}", fontcolor="{c["off_text"]}"'
        lines.append(f'"{edge[0]}" -> "{edge[1]}" [label="{label}", {style}];')
    return "\n".join([*lines, "}"])
