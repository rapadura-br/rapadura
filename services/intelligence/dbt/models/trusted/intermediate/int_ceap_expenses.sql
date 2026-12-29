with expenses as (
    select
        *,
        case
            when regexp_full_match({{ document_digits('supplier_document') }}, '[0-9]{11}') then true
            when regexp_full_match({{ document_digits('supplier_document') }}, '[0-9]{14}') then false
        end as supplier_is_individual
    from {{ ref('stg_ceap__expenses') }}
)
select
    record_key,
    raw_key,
    'camara:' || registration_id as politician_id,
    deputy_name,
    party,
    state,
    supplier_document,
    supplier_name,
    {{ supplier_key('supplier_document') }} as supplier_key,
    subquota_number,
    document_id,
    document_value_cents,
    coalesce(disallowed_value_cents, 0) as disallowed_value_cents,
    -- What a rule may cite of this expense, taken from its own row. Public: nothing else may enter (INV-6).
    struct_pack(
        dataset := 'collections_ceap',
        raw_key := raw_key,
        record_key := record_key,
        issue_date := case
            when regexp_full_match(issue_date, '[0-9]{4}-[0-9]{2}-[0-9]{2}')
                and try_cast(issue_date as date) is not null
            then issue_date
        end,
        document_value_cents := document_value_cents,
        document_url := case
            when regexp_full_match(document_url, 'https://www[.]camara[.]leg[.]br/[A-Za-z0-9._~/?#=&%+-]*')
            then document_url
        end,
        supplier_is_individual := supplier_is_individual,
        -- A sole trader is registered with a CNPJ and often carries the CPF of the owner in the name.
        supplier_name := case
            when not supplier_is_individual and not regexp_matches(supplier_name, '([0-9][ ./-]*){11}')
            then supplier_name
        end
    ) as citation
from expenses
