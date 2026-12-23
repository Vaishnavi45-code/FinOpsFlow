WITH billing AS (
    SELECT
        charge_date,
        provider_name,
        service_name,
        environment,
        effective_cost,
        billed_cost,
        consumed_quantity
    FROM {{ ref('stg_focus_billing') }}
)

SELECT
    charge_date,
    provider_name,
    service_name,
    environment,
    SUM(effective_cost) AS total_effective_cost,
    SUM(billed_cost) AS total_billed_cost,
    SUM(consumed_quantity) AS total_consumed_quantity,
    COUNT(*) AS line_item_count
FROM billing
GROUP BY
    charge_date,
    provider_name,
    service_name,
    environment
ORDER BY
    charge_date DESC,
    total_effective_cost DESC
