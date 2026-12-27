"""Pass every query the chosen model wrote in the test through today's agent and score it again. No model needed."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path += [str(ROOT / "src"), str(ROOT / "eval")]
from engine import Agent; from score import correct
Q = {q["id"]: q for q in json.load(open(ROOT / "eval/questions.json", encoding="utf-8"))}
R = json.load(open(ROOT / "results/run_gemma4_12b.json", encoding="utf-8")); state = {}
def replay(messages):
    s = state["steps"][state["i"]]; state["i"] += 1
    return json.dumps({"plan": s["plan"], "action": s["action"], "sql": s["sql"], "message": state["message"]}, ensure_ascii=False)
agent = Agent(ROOT / "data/realestate.duckdb", replay); ok = {"dev": [0, 0], "test": [0, 0]}
for r in R:
    state.update(steps=r["steps"], i=0, message=r.get("message") or "")
    out = agent.ask(r["question"]); good = correct(Q[r["id"]], out)
    ok[r["split"]][0] += good; ok[r["split"]][1] += 1
    if good != r["ok"] or out.get("note"): print(r["id"], "was", r["ok"], "now", good, out.get("note") or "")
print("score with today's code:", ok)
