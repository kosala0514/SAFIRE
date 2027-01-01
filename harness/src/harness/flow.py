"""The five steps: plan, execute, write, verify, finalize."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .execute import execute
from .llm import ModelDown
from .plan import plan
from .tools import ToolError
from .verify import verify
from .write import evidence_only, too_large, write


class State(TypedDict, total=False):
    question: str
    planned: dict
    result: dict
    sentences: list
    problems: list
    failures: int
    wording: str  # model | evidence_only | none
    note: str
    status: str   # answered | unclear | unsupported | failed
    answer: str
    options: list


def build_flow(model, tools):
    def plan_step(state: State) -> dict:
        try:
            planned = plan(model, state["question"])
        except ModelDown as exc:
            return {"status": "failed", "answer": f"The model is not available, so I could not read the question. {exc}"}
        if "status" in planned:
            return {"status": planned["status"], "answer": planned["reply"]}
        return {"planned": planned}

    def execute_step(state: State) -> dict:
        try:
            result = execute(tools, state["planned"])
        except ToolError as exc:
            return {"status": "failed", "answer": f"The run failed: {exc}" + (" Try again." if exc.retry else "")}
        if "status" in result:
            return {"status": result["status"], "answer": result["reply"], "options": result.get("options", [])}
        return {"result": result}

    def write_step(state: State) -> dict:
        result = state["result"]
        evidence = result["evidence"]
        if not evidence:  # an empty result is an answer, not an error
            return {"sentences": [], "wording": "none", "note": "No matching records were found."}
        if too_large(evidence):
            return {"sentences": evidence_only(evidence), "wording": "evidence_only",
                    "note": f"{len(evidence)} records, too many to word; listed as evidence."}
        try:
            sentences = write(model, state["question"], result["shown"], evidence, state.get("problems"))
        except (ModelDown, KeyError) as exc:
            return {"sentences": evidence_only(evidence), "wording": "evidence_only", "problems": [str(exc)],
                    "note": "The model gave no usable answer; this is the evidence itself."}
        return {"sentences": sentences, "wording": "model"}

    def verify_step(state: State) -> dict:
        if state["wording"] != "model":
            return {}
        result = state["result"]
        problems = verify(state["sentences"], result["evidence"], result["shown"])
        failures = state.get("failures", 0) + bool(problems)
        if failures > 1:
            return {"problems": problems, "failures": failures, "wording": "evidence_only",
                    "sentences": evidence_only(result["evidence"]),
                    "note": "The worded answer failed checks twice; this is the evidence itself."}
        return {"problems": problems, "failures": failures}

    def finalize_step(state: State) -> dict:
        result, planned = state["result"], state["planned"]
        lines = [x for x in (result["notice"], state.get("note")) if x]
        lines += [f"{s['text']} [{', '.join(s['cites'])}]" for s in state["sentences"]]
        if result["rule"]:
            lines.append(f"Rule used: {result['rule']}")
        lines.append("\nAsked for: " + ", ".join(f"{k} = {v}" for k, v in result["shown"].items()))
        if planned["defaults_used"]:
            lines.append("Defaults used: " + ", ".join(planned["defaults_used"]))
        if result["evidence"]:
            lines.append("Evidence:")
            for e in result["evidence"]:
                line = f"  [{e['id']}] {e['source']} {e['record_id']}"
                if state["wording"] == "model":  # otherwise the sentences above already are the values
                    line += "".join(f"\n      {k}: {v}" for k, v in e["fields"].items())
                lines.append(line)
        lines += [f"Limit: {x}" for x in result["limits"]]
        lines += [f"Gap: {x}" for x in result["gaps"]]
        lines.append(f"Data: snapshot {result['snapshot']}; {result['data_time']}")
        return {"status": "answered", "answer": "\n".join(lines)}

    graph = StateGraph(State)
    for name, step in (("plan", plan_step), ("execute", execute_step), ("write", write_step),
                       ("verify", verify_step), ("finalize", finalize_step)):
        graph.add_node(name, step)
    graph.add_edge(START, "plan")
    graph.add_conditional_edges("plan", lambda s: END if s.get("status") else "execute", ["execute", END])
    graph.add_conditional_edges("execute", lambda s: END if s.get("status") else "write", ["write", END])
    graph.add_edge("write", "verify")
    graph.add_conditional_edges(
        "verify", lambda s: "write" if s["wording"] == "model" and s["problems"] else "finalize", ["write", "finalize"])
    graph.add_edge("finalize", END)
    return graph.compile()
