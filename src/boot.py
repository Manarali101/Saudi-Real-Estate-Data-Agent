"""Everything the page shows before any question is typed: the city models and the ready answers.

Run directly to write a single-file preview of the page that needs no server."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from engine import Places, connect, run
from present import present
EXAMPLES = [34, 46, 70, 78, 92, 108]
def view(con, out):
    p = present(con, out)
    if p.get("basis"): p["few"] = int("".join(ch for ch in p["basis"] if ch.isdigit())) < 30
    return p
def boot():
    con = connect(ROOT / "data/realestate.duckdb"); plan = {}
    for city, low in (("جدة", 100), ("الرياض", 100), ("مكة المكرمة", 50)):
        rows = con.execute("""with s as (select district, median(price_per_sqm) filter (year=2025) m, count(*) filter (year=2025) n,
              median(price_per_sqm) filter (year=2024) p, count(*) filter (year=2024) np
              from sales where city=? and usage='سكني' and district not in ('أخرى','خارج حدود الأحياء') group by 1),
            r as (select district, sum(avg_rent*contracts)/sum(contracts) r from rents_district where city=? and unit='شقة' and year=2025 and avg_rent is not null group by 1 having sum(contracts)>=50)
            select s.district, n, round(m), case when np>=50 then round(p) end, round(r) from s left join r using (district) where n>=? order by n desc""", [city, city, low]).fetchall()
        plan[city] = [dict(zip("dnmpr", r)) for r in rows]
    runs = {r["id"]: r for r in json.load(open(ROOT / "results/run_gemma4_12b.json"))}; ex = []
    for i in EXAMPLES:
        r = runs[i]; o = {k: r.get(k) for k in ("question", "places", "steps", "action", "sql", "message", "columns", "rows")}
        if o["action"] == "answer": o["columns"], o["rows"] = run(con, o["sql"])
        if o["action"] == "clarify": o |= Places(con).hint(o["question"])[1]
        o["view"] = view(con, o); o["steps"] = [{"attempt": s["attempt"]} for s in o["steps"]]; ex.append(o)
    return {"plan": plan, "examples": ex}
if __name__ == "__main__":
    import base64
    b = boot() | {"demo": True}; h = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    h = h.replace("/*BOOT*/null", json.dumps(b, ensure_ascii=False).replace("</", "<\\/"))
    for n in [f"{n}-{f}-wght-normal.woff2" for n in ("reem-kufi", "readex-pro") for f in ("arabic", "latin")]:
        h = h.replace(f"static/{n}", "data:font/woff2;base64," + base64.b64encode((ROOT / "app/static" / n).read_bytes()).decode())
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "preview.html"); out.write_text(h, encoding="utf-8"); print(len(h), [len(v) for v in b["plan"].values()])
