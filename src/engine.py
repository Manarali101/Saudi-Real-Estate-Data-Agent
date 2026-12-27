"""Question in Arabic -> places -> SQL from a language model -> safety check -> run -> repair -> answer.

`llm` is any function(messages) -> text, so the same agent runs with Ollama in the tests and Transformers in the app.
"""
import json, re, threading
from pathlib import Path
import duckdb, sqlglot
from sqlglot import exp

TABLES = {"sales", "rents_city", "rents_district"}
MAX_ROWS = 200

# ---------------------------------------------------------------- places
def norm(s):
    s = re.sub(r"[\u064b-\u0652\u0640]", "", str(s)).translate(str.maketrans("أإآٱةىئؤ٠١٢٣٤٥٦٧٨٩", "ااااهييو0123456789"))
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\bعبد (?=ال)", "عبد", s)
    return re.sub(r"ء(?= |$)", "", s)

ALIAS_CITY = {"مكه": "مكة المكرمة", "المدينه": "المدينة المنورة", "جازان": "جيزان", "الحسا": "الاحساء", "الهفوف": "الهفوف"}
ALIAS_REGION = {"الشرقيه": "الشرقية", "المنطقه الشرقيه": "الشرقية", "المدينه": "المدينة المنورة", "مكه": "مكة المكرمة"}
DISTRICT_WORDS = {"حي", "بحي", "لحي", "وحي", "الحي", "حيي"}
REGION_WORDS = {"منطقه", "بمنطقه", "لمنطقه", "ومنطقه", "المنطقه"}

def strip_prefix(tok):
    """Forms of a word without attached و ف ب ل (بجده -> جده, للرياض -> الرياض)."""
    out = [tok]
    for t in (tok, tok[1:] if tok[:1] in "وف" else tok):
        out.append(t)
        if t.startswith("لل"): out.append("ال" + t[2:])
        elif t[:1] in "بل" and len(t) > 3: out.append(t[1:])
    return list(dict.fromkeys(out))

class Places:
    def __init__(self, con):
        self.city, self.region, self.district = {}, {}, {}
        for (c,) in con.execute("select distinct city from sales union select city from rents_city where year<=2024").fetchall():
            self.city.setdefault(norm(c), c)
        for (r,) in con.execute("select distinct region from sales").fetchall():
            self.region[norm(r)] = r
        for c, d in con.execute("select distinct city,district from sales union select distinct city,district from rents_district").fetchall():
            self.district.setdefault(norm(d), {}).setdefault(d, set()).add(c)
        self.busy = {(c, norm(d)) for c, d in con.execute("select city,district from sales group by 1,2 having count(*)>=300").fetchall()}
        self.known = {norm(d) for (d,) in con.execute("select district from sales group by 1 having count(*)>=3000").fetchall()}
        big = con.execute("select city from sales group by 1 order by count(*) desc limit 60").fetchall()
        self.big = [c for (c,) in big]
        self.city.update({k: v for k, v in ALIAS_CITY.items() if v in self.city.values()})
        self.region.update(ALIAS_REGION)

    def _match(self, toks, i, table, longest=6):
        for n in range(min(longest, len(toks) - i), 0, -1):
            tail = toks[i + 1:i + n]
            for head in strip_prefix(toks[i]):
                k = " ".join([head] + tail)
                if k in table: return table[k], n
        return None, 0

    def _place_after_ba(self, toks, i):
        return any(" ".join([h] + toks[i + 1:i + n]) in self.city for h in strip_prefix(toks[i])[1:] for n in (1, 2, 3))

    def find(self, question):
        toks = [t for t in norm(question).split() if t not in ("بالكامل", "كامل", "كاملا")]
        cities, regions, dist, used = [], [], [], set()
        for i, t in enumerate(toks):                         # region named as a region
            if t in REGION_WORDS and i + 1 < len(toks):
                r, n = self._match(toks, i + 1, self.region) if t != "المنطقه" else (None, 0)
                if t == "المنطقه": r, n = self._match(toks, i, self.region); start = i
                else: start = i + 1
                if r: regions.append(r); used |= set(range(i, start + n))
        i = 0
        while i < len(toks):                                  # district after the word حي
            if toks[i] in DISTRICT_WORDS and i + 1 < len(toks):
                d, n = self._match(toks, i + 1, self.district)
                if d and self._place_after_ba(toks, i + 1): d = None   # "اغلى حي بجدة": جدة is where, not the district
                if d: dist.append(d); used |= set(range(i, i + 1 + n)); i += n
            i += 1
        i = 0
        while i < len(toks):                                  # cities, then regions that are not cities
            if i not in used:
                c, n = self._match(toks, i, self.city, 4)
                r, m = self._match(toks, i, self.region, 3)
                if c and n >= m and not used & set(range(i, i + n)): cities.append(c); used |= set(range(i, i + n)); i += n; continue
                if r and not used & set(range(i, i + m)): regions.append(r); used |= set(range(i, i + m)); i += m; continue
            i += 1
        # small towns share names with big-city districts: "بالروضة جدة" is the district, "بالروضة" alone needs a question
        for c in [c for c in cities if c not in self.big and norm(c) in self.district]:
            homes = set().union(*self.district[norm(c)].values()) - {c}
            if homes & (set(cities) - {c}) or (len(cities) == 1 and not dist and norm(c) in self.known):
                cities.remove(c); dist.append(self.district[norm(c)])
        i = 0
        while cities and i < len(toks):                       # a district without حي, only inside a named city
            bare = next((t for t in strip_prefix(toks[i]) if t.startswith("ال")), toks[i])
            if i not in used:
                d, n = self._match(toks, i, self.district)
                d = d and {k: v & set(cities) for k, v in d.items() if v & set(cities)}
                if d and bare not in COMMON and (n > 1 or len(toks[i]) > 3 and bare.startswith("ال") or any((c, t) in self.busy for c in cities for t in strip_prefix(toks[i]))): dist.append(d); used |= set(range(i, i + n)); i += n; continue
            i += 1
        if not (cities or regions or dist):                   # "كم المتر في النرجس": a well-known district on its own
            for i, t in enumerate(toks):
                for b in strip_prefix(t):
                    if b.startswith("ال") and b not in COMMON and b in self.known and (b != t or toks[i - 1:i] == ["في"]):
                        dist.append(self.district[b]); break
        u = lambda x: list(dict.fromkeys(x))
        return {"cities": u(cities), "regions": u(regions), "districts": dist}

    def hint(self, question):
        p = self.find(question)
        lines, ask = [], None
        lines += [f"city = '{c}'" for c in p["cities"]] + [f"region = '{r}'" for r in p["regions"]]
        for d in p["districts"]:
            where = {k: (v & set(p["cities"]) if p["cities"] else v) for k, v in d.items()}
            names = [k for k, v in where.items() if v] or list(d)
            lines.append("district = '%s'" % names[0] if len(names) == 1 else "district in (%s)" % ", ".join(f"'{k}'" for k in names))
            homes = set().union(*d.values())
            if not p["cities"] and not p["regions"] and len(homes) > 1:
                top = [c for c in self.big if c in homes][:4]
                ask = {"message": f"حي {names[0]} موجود في {len(homes)} مدينة. أي مدينة تقصد؟", "options": top}
        return "\n".join(dict.fromkeys(lines)), ask

COMMON = {norm(w) for w in "السكني السكنية التجاري التجارية الزراعي الزراعية الشقق الشقة العام السنة الربع الاول الثاني الثالث الرابع الصفقات العقارات العقارية المتر المدينة المنطقة المملكة الاعلى الاكثر الأراضي الاحياء الايجار السوق اللي الحين الواحد الفترة المربع المتوسط الوسيط أخرى أحد مشرف جبره نجد هجر واسط اركان تيه مخطط".split()}

# ---------------------------------------------------------------- prompt
SYSTEM = """You are a data analyst. You turn Arabic questions (formal or Saudi dialect) about Saudi real estate into ONE DuckDB SQL query.

TABLES
sales: one row per property sale deal, 2020-01-01 to 2026-03-31
  deal_date DATE, year INT, quarter INT (1-4), region, city, district,
  usage ('سكني' residential, 'تجاري' commercial, 'زراعي' agricultural), properties INT,
  price_sar (total deal price), area_sqm, price_per_sqm
rents_city: rent contracts per city and quarter, 2019 Q1 to 2026 Q1
  year, quarter, region, city, unit, usage, contracts, avg_rent (SAR per YEAR, residential units only), avg_rent_per_sqm
rents_district: rent contracts per district and quarter, 2025 Q1 to 2026 Q1 ONLY
  year, quarter, region, city, district, unit, usage, contracts, avg_rent (SAR per YEAR, residential only), avg_rent_per_sqm
unit is one of: 'شقة' apartment, 'استديو' studio, 'فيلا' villa, 'دور' floor, 'دوبلاكس' duplex (usage 'سكني'); 'محل' shop, 'مكتب' office, 'معرض تجاري' showroom (usage 'تجاري')

RULES
1. Sale price per metre: median(price_per_sqm). Typical deal value: median(price_sar). Never avg() for prices.
2. Average rent over several rows: sum(avg_rent*contracts)/sum(contracts) with avg_rent is not null. Same form for avg_rent_per_sqm. Number of rent contracts: sum(contracts).
3. "صفقة", "بيع", "سعر المتر" mean sales. "ايجار", "عقد" mean rents. For a district's rent use rents_district, otherwise rents_city.
4. Filter usage only if the question says سكني, تجاري or زراعي. Do not add filters the question did not ask for.
5. Use the place values given under PLACES exactly as written. A city is not a region: مدينة/plain name -> city, منطقة -> region.
6. Percentages are 0-100. Change from A to B is 100.0*(B-A)/A.
7. For rankings return the name and the value. Give "each year/quarter/month" one row per period in time order.
8. The last full year is 2025. The newest data is March 2026.

WHEN THE DATA CANNOT ANSWER use action "refuse": sale prices of villas or apartments (sales have no property type), rooms, building age, buyers or sellers, companies, mortgages, forecasts, advice, places outside Saudi Arabia, sales before 2020 or anything after March 2026, district rents before 2025, shop or office rent amounts from 2025 on, requests to change or delete data, unrelated topics.

Reply with JSON only: {"plan": "short plan in English", "action": "sql" or "refuse", "sql": "query or empty", "message": "if refusing, one short Arabic sentence saying why, else empty"}"""

SHOTS = [
 ("كم صفقة تجارية صارت في ينبع سنة 2022؟", "city = 'ينبع'",
  {"plan": "count commercial sales in the city in 2022", "action": "sql", "sql": "select count(*) as deals from sales where city = 'ينبع' and year = 2022 and usage = 'تجاري'", "message": ""}),
 ("كم زاد ايجار الدور في تبوك بين 2021 و2024 بالمية؟", "city = 'تبوك'",
  {"plan": "weighted average yearly rent of floors per year, then percent change", "action": "sql", "sql": "with r as (select year, sum(avg_rent*contracts)/sum(contracts) as rent from rents_city where city = 'تبوك' and unit = 'دور' and avg_rent is not null and year in (2021, 2024) group by year) select 100.0*(max(rent) filter (year = 2024) - max(rent) filter (year = 2021))/max(rent) filter (year = 2021) as change_pct from r", "message": ""}),
 ("ما أغلى ثلاثة أحياء تجارية في الطائف عام 2024 بشرط 20 صفقة على الأقل؟", "city = 'الطائف'",
  {"plan": "median commercial price per sqm by district with at least 20 deals, top 3", "action": "sql", "sql": "select district, median(price_per_sqm) as sqm_price from sales where city = 'الطائف' and year = 2024 and usage = 'تجاري' group by district having count(*) >= 20 order by sqm_price desc limit 3", "message": ""}),
 ("كم حمام في البيوت اللي انباعت بنجران؟", "city = 'نجران'",
  {"plan": "bathrooms are not in the data", "action": "refuse", "sql": "", "message": "البيانات ما فيها عدد الحمامات، فيها السعر والمساحة والموقع والتاريخ بس."}),
]

def user_msg(question, hint):
    return f"PLACES\n{hint or '(none found)'}\n\nQUESTION\n{question}"

def build_messages(question, hint):
    m = [{"role": "system", "content": SYSTEM}]
    for q, h, a in SHOTS:
        m += [{"role": "user", "content": user_msg(q, h)}, {"role": "assistant", "content": json.dumps(a, ensure_ascii=False)}]
    return m + [{"role": "user", "content": user_msg(question, hint)}]

SCHEMA = {"type": "object", "properties": {"plan": {"type": "string"}, "action": {"type": "string", "enum": ["sql", "refuse"]},
          "sql": {"type": "string"}, "message": {"type": "string"}}, "required": ["plan", "action", "sql", "message"]}

def parse(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            d = json.loads(m[0], strict=False)
            return {k: str(d.get(k) or "") for k in ("plan", "action", "sql", "message")}
        except json.JSONDecodeError: pass
    m = re.search(r"```(?:sql)?\s*(.+?)```", text, re.S)
    return {"plan": "", "action": "sql" if m else "invalid", "sql": m[1] if m else "", "message": ""}

# ---------------------------------------------------------------- safety
class Unsafe(ValueError): pass
FUNCTIONS = set("""AND OR XOR CASE IF COALESCE NULLIF GREATEST LEAST CAST TRY_CAST ABS ROUND FLOOR CEIL SQRT SAFE_DIVIDE
    COUNT COUNT_IF SUM AVG MEDIAN MIN MAX STDDEV STDDEV_SAMP STDDEV_POP VARIANCE QUANTILE QUANTILE_CONT PERCENTILE_CONT PERCENTILE_DISC APPROX_QUANTILE MODE
    ANY_VALUE FIRST LAST ARG_MAX ARG_MIN MAX_BY MIN_BY
    ROW_NUMBER RANK DENSE_RANK LAG LEAD FIRST_VALUE LAST_VALUE NTILE PERCENT_RANK
    YEAR QUARTER MONTH DAY DAY_OF_WEEK DAYOFWEEK EXTRACT DATE_PART DATE_TRUNC TIMESTAMP_TRUNC DATE DATE_DIFF DATEDIFF MAKE_DATE STRFTIME TIME_TO_STR MONTHNAME LAST_DAY TS_OR_DS_TO_DATE CURRENT_DATE
    LOWER UPPER TRIM CONCAT EXISTS""".split())

def guard(sql):
    """Only one SELECT over the three tables, using functions from a known list. Anything else stops here."""
    if len(sql) > 4000: raise Unsafe("query too long")
    try: trees = [t for t in sqlglot.parse(sql, read="duckdb") if t is not None]
    except sqlglot.errors.SqlglotError as e: raise ValueError("syntax: " + str(e).split("\n")[0][:200])
    if len(trees) != 1 or not isinstance(trees[0], (exp.Select, exp.SetOperation)):
        raise Unsafe("only a single SELECT is allowed")
    t = trees[0]
    if any(t.find_all(exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Command, exp.Copy, exp.Into)):
        raise Unsafe("only a single SELECT is allowed")
    if any(w.args.get("recursive") for w in t.find_all(exp.With)): raise Unsafe("recursive queries are not allowed")
    ctes = {c.alias_or_name.lower() for c in t.find_all(exp.CTE)}
    used = list(t.find_all(exp.Table))
    for tb in used:
        if isinstance(tb.this, exp.Func) or not tb.name: raise Unsafe("table functions are not allowed")
        if tb.db or tb.catalog or tb.name.lower() not in TABLES | ctes: raise Unsafe(f"unknown table {tb.name}")
    if not any(tb.name.lower() in TABLES for tb in used): raise Unsafe("the query does not read the data")
    for f in t.find_all(exp.Func):
        name = (f.name if isinstance(f, exp.Anonymous) else f.sql_name()).upper()
        if name not in FUNCTIONS: raise ValueError(f"function {name} is not available, use plain aggregates")
    return sql.strip().rstrip(";")

MIN_DEALS = 30
def enough_deals(sql):
    """A price or rent ranking of places counts only places with at least MIN_DEALS deals or contracts.
    One odd deal must not put a district on top. Leaves the query alone if it already sets its own minimum."""
    t = sqlglot.parse_one(sql, read="duckdb")
    if not isinstance(t, exp.Select) or len(list(t.find_all(exp.Select))) > 1 or not t.args.get("order") or not t.args.get("group") or t.args.get("having"): return sql, None
    names = {c.name.lower() for g in t.args["group"].expressions for c in ([g] if isinstance(g, exp.Column) else [t.selects[int(g.name) - 1]] if g.is_int else [])  for c in c.find_all(exp.Column)}
    text = " ".join(e.sql().lower() for e in t.selects)
    price = re.search(r"(median|avg|quantile\w*)\(\s*(price_|avg_rent)|avg_rent\w*\s*\*\s*contracts", text)
    place = names & {"district", "city"}
    if not price or not place or names - {"district", "city", "region"}: return sql, None
    named = t.args.get("where").sql().lower() if t.args.get("where") else ""
    if re.search(r"\b(%s)\s+in\s*\(" % "|".join(place), named) and " not " not in named: return sql, None       # the visitor named the places
    table = t.find(exp.Table).name.lower()
    t = t.having(f"{'count(*)' if table == 'sales' else 'sum(contracts)'} >= {MIN_DEALS}")
    if "district" in place and "خارج حدود" not in named: t = t.where("district not in ('أخرى', 'خارج حدود الأحياء')")
    return t.sql(dialect="duckdb"), f"الترتيب للأماكن اللي فيها {MIN_DEALS} {'صفقة' if table == 'sales' else 'عقد'} أو أكثر، عشان صفقة وحدة غريبة ما تتصدر."

HOMES = ("شقة", "استديو", "فيلا", "دور", "دوبلاكس")
def yearly_rent(question, sql):
    """"Rent" of a home means per year. The per-metre column is only for questions that mention the metre."""
    if "avg_rent_per_sqm" in sql.lower() and not re.search(r"متر|مربع|م2", norm(question)) and any(f"'{u}'" in sql for u in HOMES):
        return re.sub(r"avg_rent_per_sqm", "avg_rent", sql, flags=re.I)
    return sql

def period_note(sql):
    if re.search(r"\b(year|deal_date|quarter)\b", sql, re.I): return None
    t = sql.lower()
    first = "2025" if "rents_district" in t else "2019" if "rents_city" in t else "2020"
    return f"السؤال ما حدد سنة، فالحساب على كل الفترة من {first} إلى مارس 2026."

def connect(path):
    con = duckdb.connect(str(path), read_only=True, config={"enable_external_access": "false", "memory_limit": "1GB", "threads": "2", "max_temp_directory_size": "0GB", "lock_configuration": "true"})
    return con

def run(con, sql, seconds=10):
    cur = con.cursor()                                   # one cursor per query, so visitors do not share state
    timer = threading.Timer(seconds, cur.interrupt); timer.start()
    try:
        r = cur.execute(sql)
        cols = [d[0] for d in r.description]
        rows = r.fetchmany(MAX_ROWS)
    finally: timer.cancel()
    return cols, [[v.isoformat() if hasattr(v, "isoformat") else (float(v) if type(v).__name__ == "Decimal" else v) for v in row] for row in rows]

def is_empty(rows):
    return not rows or all(v is None or v == 0 for row in rows for v in row if not isinstance(v, str)) and not any(isinstance(v, str) for row in rows for v in row)

# ---------------------------------------------------------------- agent
class Agent:
    def __init__(self, db, llm, use_places=True, retries=2):
        self.con = connect(db); self.places = Places(self.con)
        self.llm, self.use_places, self.retries = llm, use_places, retries

    def ask(self, question):
        hint, ask = self.places.hint(question) if self.use_places else ("", None)
        out = {"question": question, "places": hint, "steps": []}
        if ask: return out | {"action": "clarify"} | ask
        msgs = build_messages(question, hint)
        for attempt in range(self.retries + 1):
            text = self.llm(msgs); a = parse(text)
            step = {"attempt": attempt + 1, "plan": a["plan"], "action": a["action"], "sql": a["sql"]}
            out["steps"].append(step)
            if a["action"] == "refuse":
                return out | {"action": "refuse", "message": a["message"] or "البيانات ما تكفي للإجابة على هذا السؤال."}
            try:
                if a["action"] != "sql": raise ValueError("the reply was not valid JSON")
                sql = guard(yearly_rent(question, a["sql"])); note = None
                try: better, note = enough_deals(sql)
                except Exception: better = sql
                cols, rows = run(self.con, better)
                if better != sql and is_empty(rows): cols, rows = run(self.con, sql); note = None
                elif better != sql: sql = better
                note = " ".join(x for x in (note, period_note(sql)) if x) or None
                step["rows"] = len(rows)
                if is_empty(rows):
                    shops = any(f"'{u}'" in sql for u in ("محل", "مكتب", "معرض تجاري"))
                    raise ValueError("the query ran but returned nothing. Check place names, table and period. " + ("Shop and office rents are only in rents_city, column avg_rent_per_sqm, years 2019 to 2024. " if shops else "") + "If the data does not cover it, use action refuse")
                return out | {"action": "answer", "sql": sql, "columns": cols, "rows": rows, "note": note}
            except Unsafe as e:
                step["error"] = str(e)
                return out | {"action": "refuse", "message": "مسموح لي أقرأ البيانات فقط."}
            except Exception as e:
                step["error"] = str(e)[:400]
                msgs = msgs + [{"role": "assistant", "content": text}, {"role": "user", "content": f"That failed: {step['error']}\nFix it and reply with the same JSON format."}]
        empty = "returned nothing" in out["steps"][-1].get("error", "")
        return out | {"action": "refuse" if empty else "failed", "message": "ما لقيت بيانات تطابق السؤال." if empty else "ما قدرت أكتب استعلام صحيح لهذا السؤال."}
