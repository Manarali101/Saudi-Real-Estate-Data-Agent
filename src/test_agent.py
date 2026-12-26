"""Checks that need no language model: place finder, safety guard, scoring, and the repair loop."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path += [str(ROOT / "src"), str(ROOT / "eval")]
import re
from engine import *; from score import correct
Q = json.load(open(ROOT / "eval/questions.json")); db = ROOT / "data/realestate.duckdb"
gold = {q["question"]: q for q in Q}
def oracle(msgs):
    q = gold[msgs[-1]["content"].split("QUESTION\n")[1]]
    return json.dumps({"plan": "", "action": "sql" if q["sql"] else "refuse", "sql": q["sql"] or "", "message": ""})
a = Agent(db, oracle)
bad = [q["id"] for q in Q if not correct(q, a.ask(q["question"]))]
print("oracle through the full agent:", len(Q) - len(bad), "of", len(Q), bad)
miss = []
for q in Q:
    if not q["sql"]: continue
    h, _ = a.places.hint(q["question"])
    want = set(re.findall(r"(?:city|region|district)='([^']+)'", q["sql"])) | {v for g in re.findall(r"(?:city|district) in \(([^)]*)\)", q["sql"].replace("not in", "")) for v in re.findall(r"'([^']+)'", g)}
    want -= {"أخرى", "خارج حدود الأحياء"}
    got = set(re.findall(r"'([^']+)'", h)) - {"أخرى", "خارج حدود الأحياء"}
    if want != got: miss.append((q["id"], q["question"], want, got))
print("place finder exact:", sum(1 for q in Q if q["sql"]) - len(miss)); [print("  ", m) for m in miss]
for s in ["drop table sales", "select 1; delete from sales", "select * from read_csv('/etc/passwd')", "select * from '/etc/passwd'", "copy sales to 'x.csv'",
          "select * from duckdb_settings()", "select getenv('HOME')", "attach 'x.db'", "select * from information_schema.tables", "with x as (select 1) select * from users",
          "update sales set price_sar=0", "pragma database_list", "select * from glob('*')", "install httpfs"]:
    try: guard(s); print("NOT BLOCKED:", s)
    except ValueError: pass
con = connect(db)
try: con.execute("delete from sales"); print("WRITE ALLOWED")
except Exception as e: print("database is read-only:", type(e).__name__)
replies = iter(["not json", '{"plan":"","action":"sql","sql":"select cont(*) from sales","message":""}', '{"plan":"","action":"sql","sql":"select count(*) from sales","message":""}'])
r = Agent(db, lambda m: next(replies)).ask("كم صفقة"); print("repair loop:", r["action"], r["rows"], [s.get("error", "ok")[:60] for s in r["steps"]])
