-- Who owns each supplier (LS-REQ-08): the partners on record or, without them, the person the supplier is named after.
select
    company_root as supplier_key,
    name_key,
    person_key,
    start_date as starts_on,
    false as is_one_person,
    source_sha256,
    source_line
from {{ ref('stg_company_partners__owners') }}
union all
select distinct
    e.supplier_key,
    n.name_key,
    n.person_key,
    null as starts_on,
    true as is_one_person,
    null as source_sha256,
    null as source_line
from {{ source('company_partners', 'supplier_names') }} n
join {{ ref('int_ceap_expenses') }} e on e.record_key = n.expense_record_key
where e.supplier_key is not null
