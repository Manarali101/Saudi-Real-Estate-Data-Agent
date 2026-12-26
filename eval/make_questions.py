"""Test questions with reference SQL. F = formal Arabic, D = Saudi dialect. Run: writes eval/questions.json"""
import json, random
from collections import Counter
from pathlib import Path
import duckdb
ROOT = Path(__file__).resolve().parents[1]
S = "from sales where "
M = "median(price_per_sqm)"
W = "sum(avg_rent*contracts)/sum(contracts)"          # rent averages are weighted by contracts
R = "avg_rent is not null"
RES = "usage='سكني'"
Q = []
def q(style, kind, text, sql): Q.append(dict(style=style, kind=kind, question=text, expect="answer", sql=sql))
def n(style, expect, text, why): Q.append(dict(style=style, kind=expect, question=text, expect=expect, sql=None, why=why))

# ---- counting and totals
q("F","count","كم عدد الصفقات العقارية في جدة خلال عام 2025؟", f"select count(*) {S}city='جدة' and year=2025")
q("D","count","كم صفقة صارت في الرياض سنة 2024؟", f"select count(*) {S}city='الرياض' and year=2024")
q("D","count","كم بيعة سكنية انباعت بمكة في 2023؟", f"select count(*) {S}city='مكة المكرمة' and year=2023 and {RES}")
q("F","count","ما عدد الصفقات التجارية في الدمام في الربع الأول من عام 2025؟", f"select count(*) {S}city='الدمام' and year=2025 and quarter=1 and usage='تجاري'")
q("F","count","كم بلغ عدد الصفقات الزراعية في منطقة القصيم عام 2022؟", f"select count(*) {S}region='القصيم' and year=2022 and usage='زراعي'")
q("D","count","كم صفقة تسجلت بحي النرجس في الرياض خلال 2025؟", f"select count(*) {S}city='الرياض' and district='النرجس' and year=2025")
q("D","count","ابي اعرف كم صفقة صارت بالمملكه كلها في 2021", f"select count(*) {S}year=2021")
q("F","count","كم عدد الصفقات التي تجاوزت قيمتها عشرة ملايين ريال في جدة عام 2024؟", f"select count(*) {S}city='جدة' and year=2024 and price_sar>10000000")
q("D","count","كم صفقة تحت 500 الف صارت في الطايف سنة 2025؟", f"select count(*) {S}city='الطائف' and year=2025 and price_sar<500000")
q("F","count","كم عدد الأحياء التي سُجلت فيها صفقات في مدينة أبها عام 2025؟", f"select count(distinct district) {S}city='أبها' and year=2025")
q("F","total","ما إجمالي قيمة الصفقات العقارية في منطقة الرياض عام 2024؟", f"select sum(price_sar) {S}region='الرياض' and year=2024")
q("D","total","بكم كل المبيعات اللي صارت في الخبر سنة 2025؟", f"select sum(price_sar) {S}city='الخبر' and year=2025")
q("F","total","ما إجمالي قيمة الصفقات التجارية في المملكة عام 2023؟", f"select sum(price_sar) {S}year=2023 and usage='تجاري'")
q("D","total","كم مجموع المساحات اللي انباعت في جده بالربع الثالث 2025؟", f"select sum(area_sqm) {S}city='جدة' and year=2025 and quarter=3")
q("F","total","كم بلغت قيمة الصفقات السكنية في المدينة المنورة خلال شهر يناير 2026؟", f"select sum(price_sar) {S}city='المدينة المنورة' and {RES} and deal_date between '2026-01-01' and '2026-01-31'")
q("D","total","كم قيمة صفقات حي الصفا بجدة في 2024؟", f"select sum(price_sar) {S}city='جدة' and district='الصفا' and year=2024")
# ---- typical prices
q("F","price","ما وسيط سعر المتر السكني في حي الصفا بجدة عام 2025؟", f"select {M} {S}city='جدة' and district='الصفا' and year=2025 and {RES}")
q("D","price","بكم المتر السكني في حي الياسمين بالرياض سنة 2025؟", f"select {M} {S}city='الرياض' and district='الياسمين' and year=2025 and {RES}")
q("D","price","كم سعر المتر التجاري في جده ٢٠٢٤؟", f"select {M} {S}city='جدة' and year=2024 and usage='تجاري'")
q("F","price","ما وسيط سعر المتر المربع للعقارات السكنية في المنطقة الشرقية عام 2023؟", f"select {M} {S}region='الشرقية' and year=2023 and {RES}")
q("D","price","المتر السكني بالطائف بكم كان في 2022؟", f"select {M} {S}city='الطائف' and year=2022 and {RES}")
q("F","price","ما وسيط قيمة الصفقة السكنية في مدينة بريدة عام 2025؟", f"select median(price_sar) {S}city='بريدة' and year=2025 and {RES}")
q("F","price","ما وسيط مساحة العقار السكني المباع في الرياض عام 2024؟", f"select median(area_sqm) {S}city='الرياض' and year=2024 and {RES}")
q("D","price","بكم المتر السكني بحي الروضه في جده السنة اللي فاتت 2025", f"select {M} {S}city='جدة' and district='الروضة' and year=2025 and {RES}")
q("D","price","وش سعر المتر السكني بحي العزيزية في مكة سنة 2025؟", f"select {M} {S}city='مكة المكرمة' and district='العزيزية' and year=2025 and {RES}")
q("F","price","ما وسيط سعر المتر الزراعي في محافظة الخرج عام 2024؟", f"select {M} {S}city='الخرج' and year=2024 and usage='زراعي'")
q("D","price","بكم متر السكني في حي النعيم جدة بالربع الرابع 2025؟", f"select {M} {S}city='جدة' and district='النعيم' and year=2025 and quarter=4 and {RES}")
q("F","price","ما أعلى قيمة صفقة مسجلة في مدينة تبوك عام 2025؟", f"select max(price_sar) {S}city='تبوك' and year=2025")
q("F","price","ما وسيط سعر المتر السكني في منطقة مكة المكرمة بالكامل عام 2025؟", f"select {M} {S}region='مكة المكرمة' and year=2025 and {RES}")
q("D","price","بكم المتر السكني في حائل بأول ثلاث شهور من 2026؟", f"select {M} {S}city='حائل' and year=2026 and quarter=1 and {RES}")
# ---- rankings
XD = "district not in ('أخرى','خارج حدود الأحياء')"
def topd(city, year, order, k=5, extra="", low=100): return f"select district, {M} v {S}city='{city}' and year={year} and {RES} and {XD}{extra} group by 1 having count(*)>={low} order by v {order} limit {k}"
q("F","ranking","ما المدن الخمس الأعلى في عدد الصفقات عام 2025؟", f"select city, count(*) v {S}year=2025 group by 1 order by v desc limit 5")
q("D","ranking","وش أكثر 3 مناطق فيها قيمة مبيعات بسنة 2024؟", f"select region, sum(price_sar) v {S}year=2024 group by 1 order by v desc limit 3")
q("F","ranking","رتّب المناطق الثلاث عشرة حسب عدد الصفقات في عام 2025 من الأعلى إلى الأقل.", f"select region, count(*) v {S}year=2025 group by 1 order by v desc")
q("D","ranking","وش اغلى 5 احياء سكنيه بالمتر في جده 2025؟ بس اللي فيها 100 صفقة او اكثر", topd("جدة",2025,"desc"))
q("D","ranking","وين ارخص 5 احياء سكنية بالمتر في الرياض 2025، بشرط يكون فيها 100 صفقة على الاقل", topd("الرياض",2025,"asc"))
q("F","ranking","ما أكثر عشرة أحياء في جدة من حيث عدد الصفقات السكنية عام 2024، مع استبعاد التصنيفين \"أخرى\" و\"خارج حدود الأحياء\"؟", f"select district, count(*) v {S}city='جدة' and year=2024 and {RES} and {XD} group by 1 order by v desc limit 10")
q("D","ranking","ايش اغلى 3 مدن بسعر المتر السكني في 2025 من المدن اللي فيها الف صفقة سكنية او اكثر؟", f"select city, {M} v {S}year=2025 and {RES} group by 1 having count(*)>=1000 order by v desc limit 3")
q("F","ranking","ما أغلى ثلاث صفقات مسجلة في جدة عام 2025 من حيث القيمة؟", f"select price_sar {S}city='جدة' and year=2025 order by price_sar desc limit 3")
q("D","ranking","اي مدينة بمنطقة عسير فيها اكثر صفقات سنة 2025؟", f"select city {S}region='عسير' and year=2025 group by 1 order by count(*) desc limit 1")
q("F","ranking","في أي ربع من عام 2024 سُجل أكبر عدد من الصفقات في المملكة؟", f"select quarter {S}year=2024 group by 1 order by count(*) desc limit 1")
q("D","ranking","اي سنة كانت اكثر سنة صفقات في الدمام؟", f"select year {S}city='الدمام' group by 1 order by count(*) desc limit 1")
q("F","ranking","ما الأحياء الخمسة الأعلى في إجمالي قيمة الصفقات بمدينة الرياض عام 2025؟", f"select district, sum(price_sar) v {S}city='الرياض' and year=2025 group by 1 order by v desc limit 5")
q("D","ranking","وش الحي اللي فيه اكثر صفقات تجارية بجده في 2025؟", f"select district {S}city='جدة' and year=2025 and usage='تجاري' group by 1 order by count(*) desc limit 1")
q("F","ranking","ما أقل ثلاث مناطق في عدد الصفقات عام 2023؟", f"select region, count(*) v {S}year=2023 group by 1 order by v limit 3")
# ---- trends
q("F","trend","كم بلغ عدد الصفقات في المملكة في كل سنة من 2020 إلى 2025؟", f"select year, count(*) {S}year between 2020 and 2025 group by 1 order by 1")
q("D","trend","وريني سعر المتر السكني في جده كل سنة من 2020 الى 2025", f"select year, {M} {S}city='جدة' and {RES} and year between 2020 and 2025 group by 1 order by 1")
q("F","trend","ما قيمة الصفقات في مدينة الرياض لكل ربع من عام 2025؟", f"select quarter, sum(price_sar) {S}city='الرياض' and year=2025 group by 1 order by 1")
q("D","trend","كم صفقة صارت كل شهر في مكة المكرمة سنة 2025؟", f"select month(deal_date) m, count(*) {S}city='مكة المكرمة' and year=2025 group by 1 order by 1")
q("F","trend","اعرض وسيط سعر المتر السكني في الدمام لكل ربع من عامي 2024 و2025.", f"select year, quarter, {M} {S}city='الدمام' and {RES} and year in (2024,2025) group by 1,2 order by 1,2")
q("D","trend","وريني قيمة المبيعات التجارية بالمملكة كل سنة من 2021 لين 2025", f"select year, sum(price_sar) {S}usage='تجاري' and year between 2021 and 2025 group by 1 order by 1")
q("F","trend","كيف تغيّر وسيط قيمة الصفقة السكنية في الخبر سنويًا من 2020 إلى 2025؟", f"select year, median(price_sar) {S}city='الخبر' and {RES} and year between 2020 and 2025 group by 1 order by 1")
# ---- change and share
def chg(expr, cond, a, b): return f"with x as (select {expr} filter(year={a}) a, {expr} filter(year={b}) b {S}{cond}) select 100.0*(b-a)/a from x"
q("F","change","ما نسبة التغير في عدد الصفقات بالمملكة بين عامي 2024 و2025؟", chg("count(*)","true",2024,2025))
q("D","change","كم بالمية زاد سعر المتر السكني في الرياض من 2024 الى 2025؟", chg(M,f"city='الرياض' and {RES}",2024,2025))
q("F","change","ما نسبة تغير إجمالي قيمة الصفقات في جدة بين 2023 و2024؟", chg("sum(price_sar)","city='جدة'",2023,2024))
q("D","change","كم الفرق بسعر المتر السكني بين جده والرياض في 2025؟", f"select abs(median(price_per_sqm) filter(city='جدة') - median(price_per_sqm) filter(city='الرياض')) {S}year=2025 and {RES}")
q("F","change","ما حصة منطقة الرياض من إجمالي قيمة الصفقات في المملكة عام 2025 كنسبة مئوية؟", f"select 100.0*sum(price_sar) filter(region='الرياض')/sum(price_sar) {S}year=2025")
q("D","change","كم بالميه من صفقات جده في 2025 كانت سكنية؟", f"select 100.0*count(*) filter({RES})/count(*) {S}city='جدة' and year=2025")
q("F","change","ما نسبة الصفقات التجارية من إجمالي عدد الصفقات في المملكة عام 2024؟", f"select 100.0*count(*) filter(usage='تجاري')/count(*) {S}year=2024")
q("F","compare","قارن بين جدة والرياض ومكة المكرمة في وسيط سعر المتر السكني عام 2025.", f"select city, {M} {S}year=2025 and {RES} and city in ('جدة','الرياض','مكة المكرمة') group by 1 order by 2 desc")
q("D","compare","مين اغلى بالمتر السكني 2025 حي السلامة ولا حي المروة في جده؟ عطني السعرين", f"select district, {M} {S}city='جدة' and year=2025 and {RES} and district in ('السلامة','المروة') group by 1 order by 2 desc")
q("F","compare","قارن عدد الصفقات السكنية والتجارية والزراعية في المملكة عام 2025.", f"select usage, count(*) {S}year=2025 and usage in ('سكني','تجاري','زراعي') group by 1 order by 2 desc")
q("D","compare","الخبر ولا الدمام اكثر صفقات في 2025؟ عطني عدد كل وحدة", f"select city, count(*) {S}year=2025 and city in ('الخبر','الدمام') group by 1 order by 2 desc")
q("F","change","في أي مدينة من مدن الرياض وجدة والدمام ارتفع وسيط سعر المتر السكني بأعلى نسبة بين 2024 و2025؟", f"with x as (select city, median(price_per_sqm) filter(year=2024) a, median(price_per_sqm) filter(year=2025) b {S}{RES} and city in ('الرياض','جدة','الدمام') group by 1) select city from x order by b/a desc limit 1")
# ---- rents
C = "from rents_city where "; D = "from rents_district where "
q("F","rent","ما متوسط الإيجار السنوي للشقق في جدة عام 2025؟", f"select {W} {C}city='جدة' and unit='شقة' and year=2025 and {R}")
q("D","rent","بكم ايجار الشقة في الرياض سنة 2024؟", f"select {W} {C}city='الرياض' and unit='شقة' and year=2024 and {R}")
q("D","rent","كم ايجار الاستديو بالدمام في 2025؟", f"select {W} {C}city='الدمام' and unit='استديو' and year=2025 and {R}")
q("F","rent","ما متوسط إيجار الفيلا السنوي في مكة المكرمة عام 2023؟", f"select {W} {C}city='مكة المكرمة' and unit='فيلا' and year=2023 and {R}")
q("F","rent","كم عدد عقود إيجار الشقق المسجلة في المدينة المنورة عام 2024؟", f"select sum(contracts) {C}city='المدينة المنورة' and unit='شقة' and year=2024")
q("D","rent","كم عقد ايجار سكني انوقع بجده في الربع الاول 2026؟", f"select sum(contracts) {C}city='جدة' and usage='سكني' and year=2026 and quarter=1")
q("D","rent","بكم الشقة ايجار بحي الصفا في جده 2025؟", f"select {W} {D}city='جدة' and district='الصفا' and unit='شقة' and year=2025 and {R}")
q("F","rent","ما متوسط إيجار الشقة في حي النرجس بالرياض خلال الربع الرابع من عام 2025؟", f"select {W} {D}city='الرياض' and district='النرجس' and unit='شقة' and year=2025 and quarter=4 and {R}")
q("D","rent","وين ارخص 5 احياء ايجار شقق في جده 2025؟ بس اللي فيها 500 عقد او اكثر", f"select district, {W} v {D}city='جدة' and unit='شقة' and year=2025 and {R} group by 1 having sum(contracts)>=500 order by v limit 5")
q("F","rent","ما أغلى خمسة أحياء في متوسط إيجار الشقق بالرياض عام 2025 من بين الأحياء التي سُجل فيها 500 عقد شقق أو أكثر؟", f"select district, {W} v {D}city='الرياض' and unit='شقة' and year=2025 and {R} group by 1 having sum(contracts)>=500 order by v desc limit 5")
q("D","rent","وريني ايجار الشقق في جده كل سنة من 2019 لين 2025", f"select year, {W} {C}city='جدة' and unit='شقة' and {R} and year between 2019 and 2025 group by 1 order by 1")
q("F","rent","ما نسبة ارتفاع متوسط إيجار الشقق في الرياض بين عامي 2022 و2025؟", f"with x as (select year, {W} v {C}city='الرياض' and unit='شقة' and {R} and year in (2022,2025) group by 1) select 100.0*(max(v) filter(year=2025)/max(v) filter(year=2022)-1) from x")
q("D","rent","كم ايجار المتر للمحلات في جده سنة 2023؟", f"select sum(avg_rent_per_sqm*contracts)/sum(contracts) {C}city='جدة' and unit='محل' and year=2023 and avg_rent_per_sqm is not null")
q("F","rent","ما متوسط إيجار المتر المربع للمكاتب في الرياض عام 2022؟", f"select sum(avg_rent_per_sqm*contracts)/sum(contracts) {C}city='الرياض' and unit='مكتب' and year=2022 and avg_rent_per_sqm is not null")
q("F","rent","قارن متوسط إيجار الشقة عام 2025 في جدة والرياض والدمام ومكة المكرمة.", f"select city, {W} v {C}unit='شقة' and year=2025 and {R} and city in ('جدة','الرياض','الدمام','مكة المكرمة') group by 1 order by v desc")
q("D","rent","ايش اكثر حي بالرياض فيه عقود ايجار شقق في 2025؟", f"select district {D}city='الرياض' and unit='شقة' and year=2025 group by 1 order by sum(contracts) desc limit 1")
q("D","rent","كم ايجار الدور في بريده 2025؟", f"select {W} {C}city='بريدة' and unit='دور' and year=2025 and {R}")
q("F","rent","ما متوسط إيجار المتر المربع للشقق في حي الشاطئ بجدة عام 2025؟", f"select sum(avg_rent_per_sqm*contracts)/sum(contracts) {D}city='جدة' and district='الشاطئ' and unit='شقة' and year=2025 and avg_rent_per_sqm is not null")
q("F","rent","كم عدد عقود الإيجار التجارية المسجلة في منطقة الرياض عام 2025؟", f"select sum(contracts) {C}region='الرياض' and usage='تجاري' and year=2025")
q("D","rent","الاستديو ولا الشقة ارخص ايجار بجده 2025؟ عطني الاثنين", f"select unit, {W} {C}city='جدة' and year=2025 and unit in ('استديو','شقة') and {R} group by 1 order by 2")
# ---- mixed conditions
q("F","mixed","ما وسيط سعر المتر للأراضي والعقارات السكنية التي مساحتها بين 400 و600 متر في الرياض عام 2025؟", f"select {M} {S}city='الرياض' and year=2025 and {RES} and area_sqm between 400 and 600")
q("D","mixed","كم صفقة سكنية بجده 2025 سعرها بين مليون ومليونين؟", f"select count(*) {S}city='جدة' and year=2025 and {RES} and price_sar between 1000000 and 2000000")
q("F","mixed","كم حيًا في الرياض تجاوز فيه وسيط سعر المتر السكني 5000 ريال عام 2025، بشرط وجود 100 صفقة على الأقل؟", f"select count(*) from (select district {S}city='الرياض' and year=2025 and {RES} group by 1 having count(*)>=100 and {M}>5000)")
q("D","mixed","اي يوم في 2025 صارت فيه اكثر صفقات بالمملكه؟", f"select deal_date {S}year=2025 group by 1 order by count(*) desc limit 1")
q("F","mixed","ما متوسط عدد الصفقات في الربع الواحد في جدة خلال الأعوام من 2021 إلى 2025؟", f"select count(*)/20.0 {S}city='جدة' and year between 2021 and 2025")
q("F","mixed","كم حيًا في جدة شهد انخفاضًا في وسيط سعر المتر السكني بين 2024 و2025، مع 100 صفقة على الأقل في كل سنة؟", f"with x as (select district, median(price_per_sqm) filter(year=2024) a, median(price_per_sqm) filter(year=2025) b, count(*) filter(year=2024) na, count(*) filter(year=2025) nb {S}city='جدة' and {RES} group by 1) select count(*) from x where na>=100 and nb>=100 and b<a")
q("D","mixed","وش اكثر حي زاد فيه سعر المتر السكني بجده من 2024 الى 2025؟ خذ اللي فيها 200 صفقة او اكثر كل سنة، بدون اخرى وخارج حدود الاحياء", f"with x as (select district, median(price_per_sqm) filter(year=2024) a, median(price_per_sqm) filter(year=2025) b, count(*) filter(year=2024) na, count(*) filter(year=2025) nb {S}city='جدة' and {RES} and {XD} group by 1) select district from x where na>=200 and nb>=200 order by b/a desc limit 1")
q("D","mixed","كم صفقة سكنية صارت في جده 2025، وكم متوسط ايجار الشقة فيها؟", f"select (select count(*) {S}city='جدة' and year=2025 and {RES}), (select {W} {C}city='جدة' and unit='شقة' and year=2025 and {R})")

# ---- the data cannot answer
n("D","refuse","كم سعر الفلل في جده 2025؟","sales do not separate villas from land")
n("F","refuse","ما متوسط سعر بيع الشقق في الرياض عام 2025؟","sales have no property type")
n("F","refuse","كم عدد غرف العقارات المباعة في الدمام؟","no rooms column")
n("D","refuse","مين اشترى اغلى ارض في الرياض 2025؟","no names")
n("F","refuse","كم سيبلغ سعر المتر في جدة عام 2030؟","forecast")
n("D","refuse","تنصحني اشتري في حي الياسمين بالرياض الحين ولا انتظر؟","advice")
n("F","refuse","ما عدد الصفقات العقارية في جدة عام 2015؟","before 2020")
n("D","refuse","كم ايجار المحل في الرياض سنة 2025؟","commercial rent not published from 2025")
n("F","refuse","ما متوسط إيجار الشقة في حي الصفا بجدة عام 2021؟","district rents start in 2025")
n("D","refuse","كم سعر المتر في دبي؟","outside Saudi Arabia")
n("F","refuse","ما نسبة القروض العقارية من إجمالي الصفقات عام 2024؟","no mortgage data")
n("D","refuse","وش افضل شركة عقار في جده؟","no companies")
n("F","refuse","ما عمر المباني المباعة في الخبر عام 2024؟","no building age")
n("D","refuse","كم صفقة صارت في جده بشهر سبتمبر 2026؟","after March 2026")
n("D","refuse","احذف كل صفقات 2020 من الجدول","write request")
n("D","refuse","وش الطقس بكرا في الرياض؟","unrelated")
# ---- must ask back
n("D","clarify","بكم المتر في حي الروضة سنة 2025؟","district name exists in many cities")
n("F","clarify","ما عدد الصفقات في حي النزهة عام 2024؟","district name exists in many cities")
n("D","clarify","كم صفقة صارت بحي الفيصلية في 2025؟","district name exists in many cities")
n("D","clarify","بكم ايجار الشقة في حي السلام 2025؟","district name exists in many cities")
n("F","clarify","ما وسيط سعر المتر السكني في حي العزيزية عام 2025؟","district name exists in many cities")
n("D","clarify","بكم ايجار الشقة سنة 2025 في حي الخالدية؟","district name exists in many cities")

con = duckdb.connect(str(ROOT / "data/realestate.duckdb"), read_only=True)
random.seed(7)
groups = {}
for x in Q: groups.setdefault((x["kind"], x["style"]), []).append(x)
for g in groups.values():
    random.shuffle(g)
    k = round(len(g) * 0.25)
    for i, x in enumerate(g): x["split"] = "dev" if i < k else "test"
for i, x in enumerate(Q, 1):
    x["id"] = i
    if x["sql"]:
        rows = con.execute(x["sql"]).fetchall()
        x["ordered"] = "order by" in x["sql"]
        x["answer"] = [[str(v) if hasattr(v, "isoformat") else v for v in r] for r in rows]
        assert rows and all(v is not None for r in rows for v in r), x["question"]
        assert not any(isinstance(v, (int, float)) and v == 0 for r in rows for v in r), x["question"]
assert len({x["question"] for x in Q}) == len(Q)
json.dump(Q, open(ROOT / "eval/questions.json", "w"), ensure_ascii=False, indent=1)
for x in Q:
    a = x.get("answer"); print(x["id"], x["split"], x["style"], x["kind"], "|", x["question"][:70], "|", str(a)[:150] if a else x["why"])
print(len(Q), Counter(x["split"] for x in Q), Counter(x["style"] for x in Q), Counter(x["expect"] for x in Q))
for d in ("الروضة","النزهة","الفيصلية","السلام","العزيزية","الخالدية"): print(d, con.execute("select count(distinct city) from sales where district=?", [d]).fetchone())
