"""Run every question through the agent with local Ollama models. Saves after each question and resumes if restarted."""
import json, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path += [str(ROOT / "src"), str(ROOT / "eval")]
from engine import Agent, SCHEMA
from score import correct
Q = json.load(open(ROOT / "eval/questions.json", encoding="utf-8"))
OUT = ROOT / "results"; OUT.mkdir(exist_ok=True)

def ollama(model):
    def call(messages):
        body = {"model": model, "messages": messages, "stream": False, "think": False, "format": SCHEMA, "keep_alive": "2h",
                "options": {"temperature": 0, "seed": 7, "num_ctx": 8192, "num_predict": 900}}
        req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        for n in range(3):
            try: return json.load(urllib.request.urlopen(req, timeout=300))["message"]["content"]
            except Exception as e:
                if n == 2: raise
                time.sleep(5)
    return call

def summary(rows):
    pct = lambda f: "%d/%d" % (sum(r["ok"] for r in rows if f(r)), sum(1 for r in rows if f(r)))
    return {"test": pct(lambda r: r["split"] == "test"), "test answerable": pct(lambda r: r["split"] == "test" and r["expect"] == "answer"),
            "formal": pct(lambda r: r["split"] == "test" and r["style"] == "F" and r["expect"] == "answer"),
            "dialect": pct(lambda r: r["split"] == "test" and r["style"] == "D" and r["expect"] == "answer"),
            "should refuse": pct(lambda r: r["split"] == "test" and r["expect"] == "refuse"), "dev": pct(lambda r: r["split"] == "dev")}

def evaluate(name, model, use_places=True):
    f = OUT / f"run_{name}.json"
    rows = json.load(open(f, encoding="utf-8")) if f.exists() else []
    done = {r["id"] for r in rows}
    agent = Agent(ROOT / "data/realestate.duckdb", ollama(model), use_places=use_places)
    for q in Q:
        if q["id"] in done: continue
        t = time.time(); out = agent.ask(q["question"])
        out["rows"] = (out.get("rows") or [])[:40]
        rows.append({k: q[k] for k in ("id", "split", "style", "kind", "expect")} | {"ok": correct(q, out), "seconds": round(time.time() - t, 2)} | out)
        json.dump(rows, open(f, "w", encoding="utf-8"), ensure_ascii=False)
        if len(rows) % 10 == 0: print(f"{name}: {len(rows)}/{len(Q)} done, {sum(r['ok'] for r in rows)} correct", flush=True)
    s = summary(rows); print(name, s, flush=True)
    return s

if __name__ == "__main__":
    for arg in sys.argv[1:]:
        model, _, mode = arg.partition("+")
        evaluate(model.replace(":", "_") + ("_" + mode if mode else ""), model, use_places=mode != "noplaces")
