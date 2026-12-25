-- Singular test: ensure daily cloud spend and unit cost per premium user are never negative.
SELECT
    charge_date,
    daily_total_cost,
    cost_per_premium_user
FROM {{ ref('fct_unit_economics') }}
WHERE daily_total_cost < 0
   OR cost_per_premium_user < 0
