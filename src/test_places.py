"""Place finder on every busy district and city, in the ways people write them. No language model needed."""
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from engine import *
con = connect(ROOT / "data/realestate.duckdb"); p = Places(con)
Q = json.load(open(ROOT / "eval/questions.json")); R = {r["id"]: r for r in json.load(open(ROOT / "results/run_gemma4_12b.json"))}
print("places identical to the tested version:", sum(p.hint(q["question"])[0] == R[q["id"]]["places"] for q in Q), "of", len(Q))
T = ["بكم المتر في حي {d} في {c} سنة 2025؟", "كم صفقة صارت ب{d} {c} 2024", "ايجار الشقة في {d} ب{c}", "سعر المتر السكني بحي {d} ب{c}", "قارن حي {d} مع غيره في {c}"]
rows = con.execute("""select city, district from sales where district not in ('أخرى','خارج حدود الأحياء') group by 1,2 having count(*)>=300
    and city in (select city from sales group by 1 order by count(*) desc limit 12)""").fetchall()
bad = Counter(); ex = []
for c, d in rows:
    for t in T:
        f = p.find(t.format(d=d, c=c)); ds = {k for x in f["districts"] for k in x}
        if f["cities"] != [c] or d not in ds or len(f["districts"]) != 1: bad[t] += 1; ex.append((t.format(d=d, c=c), f["cities"], sorted(ds)))
print("districts:", len(rows) * len(T) - sum(bad.values()), "of", len(rows) * len(T), dict(bad))
if "-v" in sys.argv: [print("  ", e) for e in ex[:60]]
n = k = 0
for (c,) in con.execute("select city from sales group by 1 order by count(*) desc limit 60").fetchall():
    for t in ["كم صفقة في {c} 2025", "سعر المتر ب{c}", "وش اغلى حي ب{c}", "ارخص احياء {c}", "{c} كم صفقة فيها"]:
        f = p.find(t.format(c=c)); n += 1
        if f["cities"] == [c] and not f["districts"]: k += 1
        elif "-v" in sys.argv: print("  ", t.format(c=c), f)
print("cities:", k, "of", n)
