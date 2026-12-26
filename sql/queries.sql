-- ============================================================
-- استعلامات سوق العقار السعودي  |  DuckDB
-- الجداول: sales (صفقات البيع)، rents_city (إيجار المدن)، rents_district (إيجار الأحياء)
-- نستخدم الوسيط median بدل المتوسط لأن فيه صفقات بأسعار شاذة
-- ============================================================

-- name: 1_yearly_market
-- كم صفقة وكم قيمتها كل سنة؟ (2026 فيها أول ثلاثة شهور بس)
SELECT year,
       COUNT(*)                                 AS deals,
       ROUND(SUM(price_sar) / 1e9, 1)           AS value_billion_sar,
       MEDIAN(price_sar)                        AS median_price
FROM sales
GROUP BY year
ORDER BY year;

-- name: 2_jeddah_top_districts
-- أكثر 10 أحياء في جدة صفقات سكنية في 2025، ووسيط سعر المتر فيها
SELECT district,
       COUNT(*)                                 AS deals,
       ROUND(MEDIAN(price_per_sqm))             AS median_sqm_price
FROM sales
WHERE city = 'جدة' AND year = 2025 AND usage = 'سكني'
  AND district NOT IN ('أخرى', 'خارج حدود الأحياء')
GROUP BY district
ORDER BY deals DESC
LIMIT 10;

-- name: 3_yearly_change_big_cities
-- كم تغيّر سعر المتر السكني كل سنة في المدن الكبيرة؟  LAG تجيب قيمة السنة اللي قبلها
-- تنبيه: التغيّر يتأثر بنوع وموقع العقارات اللي انباعت كل سنة، فلا نقول "نفس العقار ارتفع سعره"
WITH yearly AS (
    SELECT city, year, MEDIAN(price_per_sqm) AS sqm_price
    FROM sales
    WHERE usage = 'سكني' AND year <= 2025
      AND city IN ('الرياض', 'جدة', 'مكة المكرمة', 'المدينة المنورة', 'الدمام')
    GROUP BY city, year
)
SELECT city, year,
       ROUND(sqm_price)                         AS sqm_price,
       ROUND(100 * (sqm_price / LAG(sqm_price) OVER (PARTITION BY city ORDER BY year) - 1), 1) AS change_pct
FROM yearly
ORDER BY city, year;

-- name: 4_top_district_per_city
-- أغلى 3 أحياء سكنية في كل مدينة كبيرة (بشرط 100 صفقة أو أكثر عشان الرقم يكون موثوق)
SELECT city, district,
       COUNT(*)                                 AS deals,
       ROUND(MEDIAN(price_per_sqm))             AS median_sqm_price
FROM sales
WHERE usage = 'سكني' AND year = 2025
  AND city IN ('الرياض', 'جدة', 'مكة المكرمة')
  AND district NOT IN ('أخرى', 'خارج حدود الأحياء')
GROUP BY city, district
HAVING COUNT(*) >= 100
QUALIFY ROW_NUMBER() OVER (PARTITION BY city ORDER BY median_sqm_price DESC) <= 3
ORDER BY city, median_sqm_price DESC;

-- name: 5_region_share_2025
-- حصة كل منطقة من قيمة المبيعات في 2025
SELECT region,
       ROUND(SUM(price_sar) / 1e9, 1)           AS value_billion_sar,
       ROUND(100 * SUM(price_sar) / SUM(SUM(price_sar)) OVER (), 1) AS share_pct
FROM sales
WHERE year = 2025
GROUP BY region
ORDER BY value_billion_sar DESC;

-- name: 6_jeddah_apartment_rent
-- متوسط إيجار الشقة السنوي في جدة، موزون بعدد العقود
SELECT year,
       SUM(contracts)                           AS contracts,
       ROUND(SUM(avg_rent * contracts) / SUM(contracts)) AS avg_yearly_rent
FROM rents_city
WHERE city = 'جدة' AND unit = 'شقة' AND avg_rent IS NOT NULL
GROUP BY year
ORDER BY year;

-- name: 7_cheapest_rent_jeddah
-- أرخص 10 أحياء إيجار شقق في جدة خلال 2025 (بشرط 500 عقد أو أكثر)
SELECT district,
       SUM(contracts)                           AS contracts,
       ROUND(SUM(avg_rent * contracts) / SUM(contracts)) AS avg_yearly_rent
FROM rents_district
WHERE city = 'جدة' AND unit = 'شقة' AND year = 2025 AND avg_rent IS NOT NULL
GROUP BY district
HAVING SUM(contracts) >= 500
ORDER BY avg_yearly_rent
LIMIT 10;

-- name: 8_quality_missing_values
-- فحص جودة: هل فيه أرقام صفقات مكررة أو قيم ناقصة؟
SELECT COUNT(*)                                 AS rows,
       COUNT(*) - COUNT(DISTINCT deal_id)       AS repeated_ids,
       COUNT(*) FILTER (WHERE price_sar IS NULL OR price_sar <= 0) AS bad_price,
       COUNT(*) FILTER (WHERE price_per_sqm IS NULL) AS without_sqm_price,
       MIN(deal_date)                           AS first_deal,
       MAX(deal_date)                           AS last_deal
FROM sales;
