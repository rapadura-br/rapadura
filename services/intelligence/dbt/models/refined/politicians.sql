-- Every deputy with a registration, with or without a finding. A field with more than one value is left out: the source
-- does not say which one holds (AD-32).
select
    politician_id,
    {% for field in ['deputy_name', 'party', 'state'] -%}
    case when count(distinct {{ field }}) = 1 then min({{ field }}) end as {{ field }}{{ ',' if not loop.last }}
    {% endfor -%}
from {{ ref('int_ceap_expenses') }}
where politician_id is not null
group by politician_id
