SELECT plant_id, production_date, production_tonnes
FROM approved_production_view
WHERE tenant_id = :tenant_id
  AND plant_id = :plant_id
  AND production_date = :production_date
