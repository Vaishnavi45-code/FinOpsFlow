WITH source_data AS (
    SELECT
        CAST(ChargePeriodStart AS DATE) AS charge_date,
        TRIM(ProviderName) AS provider_name,
        TRIM(ServiceName) AS service_name,
        TRIM(RegionName) AS region_name,
        CAST(EffectiveCost AS DOUBLE) AS effective_cost,
        CAST(BilledCost AS DOUBLE) AS billed_cost,
        CAST(ConsumedQuantity AS DOUBLE) AS consumed_quantity,
        TRIM(ConsumedUnit) AS consumed_unit,
        COALESCE(LOWER(TRIM(Environment)), 'unknown') AS environment
    FROM {{ source('raw_finops', 'focus_billing') }}
)

SELECT
    charge_date,
    provider_name,
    service_name,
    region_name,
    effective_cost,
    billed_cost,
    consumed_quantity,
    consumed_unit,
    environment
FROM source_data
WHERE charge_date IS NOT NULL
  AND effective_cost >= 0
