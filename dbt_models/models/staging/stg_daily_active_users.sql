WITH source_data AS (
    SELECT
        CAST(date AS DATE) AS activity_date,
        CAST(total_dau AS INTEGER) AS total_dau,
        CAST(premium_users AS INTEGER) AS premium_users,
        CAST(free_tier_users AS INTEGER) AS free_tier_users,
        CAST(api_requests_count AS BIGINT) AS api_requests_count
    FROM {{ source('raw_finops', 'daily_active_users') }}
)

SELECT
    activity_date,
    total_dau,
    premium_users,
    free_tier_users,
    api_requests_count
FROM source_data
WHERE activity_date IS NOT NULL
