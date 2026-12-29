select
    record_key,
    raw_key,
    nullif(trim(deputy_registration_id), '') as registration_id,
    nullif(trim(deputy_name), '') as deputy_name,
    nullif(trim(party), '') as party,
    nullif(trim(state), '') as state,
    supplier_document,
    nullif(trim(supplier_name), '') as supplier_name,
    issue_date,
    document_value_cents,
    disallowed_value_cents,
    subquota_number,
    document_id,
    nullif(trim(document_url), '') as document_url
from {{ source('collections_ceap', 'expenses') }}
