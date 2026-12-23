select
    record_key,
    raw_key,
    'camara:' || registration_id as politician_id,
    supplier_document
from {{ ref('stg_ceap__expenses') }}
