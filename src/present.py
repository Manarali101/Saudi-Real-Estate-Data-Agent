"""Turn a query result into something readable: what each column measures, its unit, how many deals it rests on, which chart fits.

Everything is read from the SQL itself, so no language model writes the numbers or the wording around them.
"""
import re
import sqlglot
from sqlglot import exp

DIMS = {"year": "السنة", "quarter": "الربع", "month": "الشهر", "city": "المدينة", "district": "الحي", "region": "المنطقة",
        "usage": "الاستخدام", "unit": "نوع العقار", "deal_date": "التاريخ", "deal_id": "رقم الصفقة", "properties": "عدد العقارات"}
MEASURES = [("avg_rent_per_sqm", "متوسط إيجار المتر", "ريال للمتر في السنة"), ("avg_rent", "متوسط الإيجار السنوي", "ريال في السنة"),
            ("price_per_sqm", "سعر المتر", "ريال للمتر"), ("price_sar", "قيمة الصفقات", "ريال"), ("area_sqm", "المساحة", "متر مربع")]

PLAIN = {"price_sar": ("قيمة الصفقة", "ريال"), "area_sqm": ("المساحة", "متر مربع"), "price_per_sqm": ("سعر المتر", "ريال للمتر"), "contracts": ("عدد عقود الإيجار", "عقد"),
         "avg_rent": ("متوسط الإيجار السنوي", "ريال في السنة"), "avg_rent_per_sqm": ("متوسط إيجار المتر", "ريال للمتر في السنة")}

def by_name(name):
    n = name.lower()
    return (DIMS[n], "") if n in DIMS else PLAIN.get(n, ("القيمة", ""))

def expand(tree, e, depth=0):
    """Replace names that are only aliases by what they stand for."""
    text = e.sql(dialect="duckdb")
    if depth > 5: return text
    for c in e.find_all(exp.Column):
        for a in tree.find_all(exp.Alias):
            if a.alias.lower() == c.name.lower() and a.this is not e and not (isinstance(a.this, exp.Column) and a.this.name.lower() == c.name.lower()):
                text += " " + expand(tree, a.this, depth + 1); break
    return text

def column(tree, item, name):
    e = item.this if isinstance(item, exp.Alias) else item
    if isinstance(e, exp.Column) and e.name.lower() in DIMS: return DIMS[e.name.lower()], ""
    if isinstance(e, exp.Subquery): t = e.sql(dialect="duckdb").lower()
    else: t = expand(tree, e).lower()
    if "date_trunc" in t or "month(" in t or "month from" in t: return "الشهر", ""
    unit = next(((l, u) for k, l, u in MEASURES if re.search(rf"\b{k}\b", t)), None)
    if re.search(r"100(\.0)?\s*\*|\*\s*100", t):
        return ("النسبة" if not re.search(r"-\s|lag\(", t) else "نسبة التغير" if re.search(r"year|quarter|lag\(", t) else "نسبة الفرق"), "%"
    if unit:
        label, u = unit
        if u == "ريال": label = "وسيط قيمة الصفقة" if "median(" in t else "أعلى قيمة صفقة" if "max(" in t and "sum(" not in t else "إجمالي قيمة الصفقات" if "sum(" in t else "قيمة الصفقة"
        if "median(" in t and label in ("سعر المتر", "المساحة"): label = "وسيط " + label
        if "sum(" in t and label == "المساحة": label = "إجمالي المساحة"
        if re.search(r"abs\(| - ", t): label = "الفرق في " + label
        return label, u
    if "contracts" in t: return "عدد عقود الإيجار", "عقد"
    if "count" in t or "properties" in t or "then 1" in t:
        inner = tree.sql(dialect="duckdb").lower()
        if re.search(r"count\(distinct district|count\(\*\)[^()]*from \(select district", inner): return "عدد الأحياء", "حي"
        return ("التغير في عدد الصفقات" if re.search(r"[a-z_)] - [a-z_(]", t) else "عدد الصفقات"), "صفقة"
    return by_name(name)

def basis(con, tree):
    """How many deals or contracts stand behind a single number. Only for a plain one-table query."""
    if not isinstance(tree, exp.Select) or tree.args.get("with_") or tree.args.get("with") or tree.args.get("group") or len(list(tree.find_all(exp.Select))) > 1: return None
    tb = list(tree.find_all(exp.Table)); w = tree.args.get("where")
    if len(tb) != 1: return None
    what = "count(*)" if tb[0].name == "sales" else "sum(contracts)"
    n = con.cursor().execute(f"select {what} from {tb[0].name} {w.sql(dialect='duckdb') if w else ''}").fetchone()[0]
    return f"محسوب من {n:,} {'صفقة' if tb[0].name == 'sales' else 'عقد إيجار'}" if n else None

def present(con, out):
    if out["action"] != "answer": return {}
    tree = sqlglot.parse_one(out["sql"], read="duckdb")
    items = tree.selects if hasattr(tree, "selects") else []
    cols = [column(tree, i, n) for i, n in zip(items, out["columns"])] if len(items) == len(out["columns"]) and not any(isinstance(i, exp.Star) for i in items) else [by_name(n) for n in out["columns"]]
    rows = out["rows"]; num = [all(isinstance(r[i], (int, float)) or r[i] is None for r in rows) and cols[i][0] not in DIMS.values() and cols[i][0] != "الشهر" for i in range(len(cols))]
    dims, vals = [i for i, v in enumerate(num) if not v], [i for i, v in enumerate(num) if v]
    labels = [c[0] for c in cols]
    if len(rows) == 1: chart = "number"
    elif len(vals) == 1 and dims and all(labels[i] in ("السنة", "الربع", "الشهر", "التاريخ") for i in dims): chart = "line"
    elif len(vals) == 1 and len(dims) == 1: chart = "bars"
    else: chart = "table"
    b = basis(con, tree) if len(rows) == 1 and cols[0][1] not in ("صفقة", "عقد") else None
    return {"columns": [{"label": l, "unit": u} for l, u in cols], "dims": dims, "vals": vals, "chart": chart, "basis": b}
