select
    record_key,
    raw_key,
    nullif(trim(deputy_registration_id), '') as registration_id,
    supplier_document
from {{ source('collections_ceap', 'expenses') }}
