"""Second opinion on the database: recompute from raw text without the build code, then compare with official totals."""
import csv, glob, gzip, io, subprocess, sys
from collections import defaultdict
from datetime import date
from pathlib import Path
import duckdb
RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "../re-data/repo")
con = duckdb.connect(str(Path(__file__).resolve().parents[1] / "data/realestate.duckdb"), read_only=True)
one = lambda q: con.execute(q).fetchone()[0]
n, val, jed = defaultdict(int), defaultdict(float), []
for f in sorted(glob.glob(str(RAW / "moj/sales/MOJ-Sales-*.csv*"))):
    if "2025-Q2" in f:
        b = subprocess.run(["git", "-C", str(RAW), "show", "bb2bf3e:moj/sales/MOJ-Sales-2025-Q2.csv"], capture_output=True).stdout
    else:
        b = gzip.open(f).read() if f.endswith("gz") else open(f, "rb").read()
    rd = csv.reader(io.StringIO(b.decode("utf-8-sig"))); h = [x.strip() for x in next(rd)]
    ix = lambda *names: next(h.index(x) for x in names if x in h)
    d, p, a, c, u, w = (ix("تاريخ الصفقة ميلادي", "التاريخ"), ix("السعر", "السعر بالريال السعودي"), ix("المساحة"),
                        ix("المدينة"), ix("تصنيف العقار"), ix("المدينة / الحي", "الحي"))
    for r in rd:
        if len(r) < len(h) or not r[d].strip(): continue
        y = next(x for x in r[d].split("/") if len(x) == 4)
        price, area = float(r[p].replace(",", "")), float(r[a].replace(",", ""))
        n[y] += 1; val[y] += price
        if y == "2025" and r[c].strip() == "جده" and r[u] == "سكني" and r[w].split("/")[-1].strip() == "الصفا": jed.append(price / area)
bad = 0
def show(name, got, want, tol):
    global bad
    ok = abs(got - want) <= tol; bad += not ok
    print(("OK  " if ok else "DIFF"), name, round(got, 3), round(want, 3))
for y in sorted(n):
    show(f"deals {y}", one(f"select count(*) from sales where year={y}"), n[y], 0)
import json
adj = defaultdict(float)
for r in json.load(open(Path(__file__).resolve().parents[1] / "results/build.json"))["repeated_total_price"]: adj[r["date"][:4]] += r["counted_too_much_sar"]
for y in sorted(n):
    show(f"value {y} (bn)", one(f"select sum(price_sar)/1e9 from sales where year={y}"), (val[y] - adj[y]) / 1e9, 0.001)
jed.sort(); m = len(jed); med = (jed[(m - 1) // 2] + jed[m // 2]) / 2
show("median SAR/sqm Jeddah Al Safa residential 2025", one("select median(price_per_sqm) from sales where year=2025 and city='جدة' and district='الصفا' and usage='سكني'"), med, 0.02)
print("deals behind it", m)
print("\nOfficial 2025 (Ministry dashboard, Al Watan): 200,275 deals, 215.27 bn SAR")
print("Database 2025:", n["2025"], round(one("select sum(price_sar)/1e9 from sales where year=2025"), 2))
sys.exit(bad > 0)
