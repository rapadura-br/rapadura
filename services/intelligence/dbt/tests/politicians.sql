-- One row for each registration of the collection. A published field is the only value of the deputy.
with source as (
    select 'camara:' || trim(deputy_registration_id) as politician_id, trim(deputy_name) as deputy_name,
        trim(party) as party, trim(state) as state
    from {{ source('collections_ceap', 'expenses') }}
    where trim(deputy_registration_id) <> ''
)
select politician_id from {{ ref('politicians') }}
group by politician_id having count(*) > 1
union all
(select politician_id from source except select politician_id from {{ ref('politicians') }})
union all
(select politician_id from {{ ref('politicians') }} except select politician_id from source)
{% for field in ['deputy_name', 'party', 'state'] %}
union all
select p.politician_id
from {{ ref('politicians') }} p
join source s on s.politician_id = p.politician_id
where p.{{ field }} is not null and s.{{ field }} <> '' and s.{{ field }} <> p.{{ field }}
{% endfor %}
