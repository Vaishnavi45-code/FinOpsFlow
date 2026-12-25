WITH daily_costs AS (
    SELECT
        charge_date,
        SUM(total_effective_cost) AS daily_total_cost,
        SUM(CASE WHEN provider_name = 'AWS' THEN total_effective_cost ELSE 0 END) AS aws_cost,
        SUM(CASE WHEN provider_name = 'Azure' THEN total_effective_cost ELSE 0 END) AS azure_cost
    FROM {{ ref('fct_daily_cloud_cost') }}
    GROUP BY charge_date
),

daily_users AS (
    SELECT
        activity_date,
        total_dau,
        premium_users,
        free_tier_users,
        api_requests_count
    FROM {{ ref('stg_daily_active_users') }}
)

SELECT
    c.charge_date,
    ROUND(c.daily_total_cost, 4) AS daily_total_cost,
    ROUND(c.aws_cost, 4) AS aws_cost,
    ROUND(c.azure_cost, 4) AS azure_cost,
    u.total_dau,
    u.premium_users,
    u.free_tier_users,
    u.api_requests_count,
    ROUND(c.daily_total_cost / NULLIF(u.total_dau, 0), 4) AS cost_per_dau,
    ROUND(c.daily_total_cost / NULLIF(u.premium_users, 0), 4) AS cost_per_premium_user,
    ROUND((c.daily_total_cost / NULLIF(u.api_requests_count, 0)) * 1000, 4) AS cost_per_1k_api_requests
FROM daily_costs AS c
LEFT JOIN daily_users AS u
    ON c.charge_date = u.activity_date
ORDER BY c.charge_date DESC
