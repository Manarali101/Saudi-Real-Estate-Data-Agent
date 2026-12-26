"""Raw open-data files -> one clean DuckDB database (sales, rents_city, rents_district)."""
import glob, io, json, re, subprocess, sys
from collections import Counter
from pathlib import Path
import duckdb
import pandas as pd

RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "../re-data/repo")
OUT = Path(__file__).resolve().parents[1]
LOG = {}

# ---------- names ----------
def key(s):
    """Spelling-insensitive key: أ/إ/آ=ا, ة=ه, ى=ي, final hamza and the space after عبد ignored."""
    s = re.sub(r"[\u064b-\u0652\u0640]", "", str(s))
    s = s.translate(str.maketrans("أإآٱةىئؤ", "ااااهييو"))
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\bعبد (?=ال)", "عبد", s)
    return re.sub(r"ء(?= |$)", "", s)

def spelling(values):
    """One written form per key. Forms with hamza or taa marbuta are the more careful spelling."""
    seen = {}
    for v, n in Counter(values).items():
        seen.setdefault(key(v), []).append((sum(c in "أإآةئؤ" for c in v), n, v))
    return {k: max(v)[2] for k, v in seen.items()}

REGIONS = {key(k): v for k, v in {
    "الرياض": "الرياض", "مكة المكرمة": "مكة المكرمة", "الشرقية": "الشرقية", "المنطقة الشرقية": "الشرقية",
    "القصيم": "القصيم", "عسير": "عسير", "المدينة المنورة": "المدينة المنورة", "المدينة المنوره": "المدينة المنورة",
    "حائل": "حائل", "جازان": "جازان", "تبوك": "تبوك", "الجوف": "الجوف", "نجران": "نجران",
    "الحدود الشمالية": "الحدود الشمالية", "الباحة": "الباحة"}.items()}

def region(s):
    k = key(s)
    return REGIONS.get(k) or REGIONS[key(re.sub(r"^منطقه ", "", k))]

def clean(s):
    s = re.sub(r"\s+", " ", str(s).replace("\xa0", " ").replace("\u0640", "")).strip()
    return re.sub(r"^أل(?=..)", "ال", s)

def num(s):
    return pd.to_numeric(s.str.replace(",", "", regex=False).str.strip(), errors="coerce")

# ---------- sales ----------
COLS = {"رقم مرجعي": "deal_id", "الرقم المرجعي للصفقة": "deal_id", "المنطقة": "region", "المدينة": "city",
        "المدينة / الحي": "district", "الحي": "district", "التاريخ": "deal_date", "تاريخ الصفقة ميلادي": "deal_date",
        "تصنيف العقار": "usage", "عدد العقارات": "properties", "السعر": "price_sar",
        "السعر بالريال السعودي": "price_sar", "المساحة": "area_sqm"}
FIX = ("moj/sales/MOJ-Sales-2025-Q2.csv", "bb2bf3e")  # current file holds 2024-Q2; this commit holds the real quarter

def load_sales():
    parts = []
    for f in sorted(glob.glob(str(RAW / "moj/sales/MOJ-Sales-*.csv*"))):
        src = f
        if f.endswith(FIX[0]):
            src = io.BytesIO(subprocess.run(["git", "-C", str(RAW), "show", f"{FIX[1]}:{FIX[0]}"],
                                            capture_output=True, check=True).stdout)
        d = pd.read_csv(src, dtype=str, encoding="utf-8-sig")
        d.columns = [c.strip() for c in d.columns]
        d = d.rename(columns=COLS)
        d = d[[c for c in dict.fromkeys(COLS.values())]]
        d["quarter_file"] = re.search(r"\d{4}-Q\d", f)[0]
        parts.append(d)
    s = pd.concat(parts, ignore_index=True)
    LOG["sales_files"], LOG["sales_raw_rows"] = len(parts), len(s)
    s = s.dropna(subset=["deal_id"])
    LOG["sales_after_empty_rows"] = len(s)
    s = s.drop_duplicates([c for c in s if c != "quarter_file"])
    LOG["sales_after_exact_duplicates"] = len(s)
    LOG["sales_repeated_ids_left"] = int(s.deal_id.duplicated().sum())
    s["deal_date"] = pd.to_datetime(s.deal_date, format="mixed")
    q = s.deal_date.dt.year.astype(str) + "-Q" + s.deal_date.dt.quarter.astype(str)
    LOG["sales_date_outside_file_quarter"] = int((q != s.quarter_file).sum())
    for c in ("price_sar", "area_sqm", "properties"):
        s[c] = num(s[c])
    s["region"] = s.region.map({v: region(v) for v in s.region.unique()})
    s["city"] = s.city.map(clean).str.replace(r"^مدينة (?=المدينة)", "", regex=True)
    s["district"] = s.district.map(clean).str.replace(r"^[^/]*/\s*", "", regex=True).str.replace(r"^ح[يى] ", "", regex=True).map(clean)
    s["usage"] = s.usage.map(clean)
    bad = ~(s.area_sqm > 0)
    LOG["sales_without_area"] = int(bad.sum())
    # One deal's total price written on every parcel in it. Same day, region and price, at least
    # 100M SAR, yet price per sqm differs more than twofold: count the price once, split by area.
    g = s[s.price_sar >= 1e8].assign(m=lambda d: d.price_sar / d.area_sqm)
    rows = []
    for (day, reg, price), d in g.groupby(["deal_date", "region", "price_sar"]):
        if len(d) > 1 and d.m.max() > 2 * d.m.min():
            s.loc[d.index, "price_sar"] = (price * d.area_sqm / d.area_sqm.sum()).round(2)
            rows.append({"date": str(day.date()), "region": reg, "price_sar": price, "rows": len(d),
                         "counted_too_much_sar": price * (len(d) - 1), "deal_ids": sorted(d.deal_id.astype(int).tolist())})
    LOG["repeated_total_price"] = rows
    s["price_per_sqm"] = (s.price_sar / s.area_sqm).where(~bad).round(2)
    return s

# ---------- rents ----------
RC = {"year": "year", "quarter": "quarter", "region_ar": "region", "city_ar": "city", "Category": "unit",
      "total_deals": "contracts", "average": "avg_rent", "السنة": "year", "الربع": "quarter", "المنطقة": "region",
      "المدينة": "city", "الحي": "district", "نوع العقار": "unit", "تصنيف العقار": "usage", "مجموع الصفقات": "contracts",
      "عدد الصفقات": "contracts", "المتوسط": "avg_rent", "متوسط الايجار": "avg_rent", "متوسط الايجار ر.س": "avg_rent",
      "متوسط الايجار لكل متر مربع": "avg_rent_per_sqm", "متوسط الايجار لكل متر مربع ر.س": "avg_rent_per_sqm"}

def load_rents(pattern):
    parts = []
    for f in sorted(glob.glob(str(RAW / pattern))):
        d = pd.read_csv(f, dtype=str, encoding="utf-8-sig")
        d.columns = [clean(c) for c in d.columns]
        d = d.rename(columns=RC)
        parts.append(d)
    r = pd.concat(parts, ignore_index=True).dropna(subset=["year"])
    raw = len(r)
    if "usage" not in r:
        r[["unit", "usage"]] = r.unit.str.split(" - ", expand=True)
    for c in ("year", "quarter"):
        r[c] = r[c].astype(int)
    for c in ("contracts", "avg_rent", "avg_rent_per_sqm"):
        if c in r: r[c] = num(r[c])
    r["region"] = r.region.map({v: region(v) for v in r.region.unique()})
    for c in ("city", "district", "unit", "usage"):
        if c in r: r[c] = r[c].map(clean)
    r = r.drop_duplicates()
    zero = ~(r.avg_rent > 0)
    info = {"raw_rows": raw, "after_exact_duplicates": len(r), "rent_hidden_as_zero": int(zero.sum()),
            "contracts_in_hidden": int(r.contracts[zero].sum()), "contracts_total": int(r.contracts.sum())}
    r.loc[zero, [c for c in ("avg_rent", "avg_rent_per_sqm") if c in r]] = None
    return r, info

def main():
    s = load_sales()
    old, LOG["rents_2019_2024"] = load_rents("rega/Rental-indicators-for*.csv")
    new, LOG["rents_2025_2026"] = load_rents("rega/quarterlies/rental/*.csv")
    # one spelling per place across all tables
    city = spelling(pd.concat([s.city, old.city, new.city]))
    dist = spelling(pd.concat([s.district, new.district]))
    LOG["city_spellings_merged"] = [int(pd.concat([s.city, old.city, new.city]).nunique()), len(city)]
    LOG["district_spellings_merged"] = [int(pd.concat([s.district, new.district]).nunique()), len(dist)]
    for t in (s, old, new):
        t["city"] = t.city.map(lambda v: city[key(v)])
    for t in (s, new):
        t["district"] = t.district.map(lambda v: dist[key(v)])
    dup = new.duplicated(["year", "quarter", "region", "city", "district", "unit", "usage"], keep=False)
    LOG["rents_2025_2026"]["repeated_keys"] = int(dup.sum())
    # two official figures for one place and unit: merge, weighting rent by contracts
    k = ["year", "quarter", "region", "city", "district", "unit", "usage"]
    def merge(d):
        w = d.contracts.where(d.avg_rent.notna())
        f = lambda c: (d[c] * w).sum() / w.sum() if w.sum() > 0 else None
        return pd.Series({"contracts": d.contracts.sum(), "avg_rent": f("avg_rent"), "avg_rent_per_sqm": f("avg_rent_per_sqm")})
    new = pd.concat([new[~dup], new[dup].groupby(k).apply(merge, include_groups=False).reset_index()], ignore_index=True)
    s["year"], s["quarter"] = s.deal_date.dt.year, s.deal_date.dt.quarter
    s = s.sort_values(["deal_date", "deal_id"])
    db = OUT / "data/realestate.duckdb"; db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.register("s", s); con.register("o", old); con.register("n", new)
    con.execute("""create table sales as select deal_id::bigint deal_id, deal_date::date deal_date, year::int "year", quarter::int "quarter",
        region, city, district, usage, properties::int properties, price_sar::double price_sar, area_sqm::double area_sqm, price_per_sqm::double price_per_sqm from s""")
    con.execute("""create table rents_district as select year::int "year", quarter::int "quarter", region, city, district, unit, usage,
        contracts::int contracts, avg_rent::double avg_rent, avg_rent_per_sqm::double avg_rent_per_sqm from n order by all""")
    con.execute("""create table rents_city as
        select year::int "year", quarter::int "quarter", region, city, unit, usage, contracts::int contracts,
               case when usage='سكني' then avg_rent end::double avg_rent,          -- homes: SAR per year
               case when usage='تجاري' then avg_rent end::double avg_rent_per_sqm  -- shops and offices: the source gives SAR per sqm
        from o
        union all
        select year, quarter, region, city, unit, usage, sum(contracts)::int,
               round(sum(contracts*avg_rent) filter (avg_rent is not null)/nullif(sum(contracts) filter (avg_rent is not null),0),2),
               round(sum(contracts*avg_rent_per_sqm) filter (avg_rent_per_sqm is not null)/nullif(sum(contracts) filter (avg_rent_per_sqm is not null),0),2)
        from rents_district group by all order by all""")
    LOG["tables"] = {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("sales", "rents_city", "rents_district")}
    LOG["sales_dates"] = [str(x) for x in con.execute("select min(deal_date),max(deal_date) from sales").fetchone()]
    con.close()
    (OUT / "results").mkdir(exist_ok=True)
    json.dump(LOG, open(OUT / "results/build.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(LOG, ensure_ascii=False, indent=1))

main()
