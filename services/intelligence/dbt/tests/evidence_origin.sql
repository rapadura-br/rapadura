-- Count all matching expenses before checking ownership. A second registration is still ambiguous.
with expenses as (
    select
        raw_key, record_key, count(*) as match_count,
        'camara:' || min(nullif(trim(deputy_registration_id), '')) as politician_id
    from {{ source('collections_ceap', 'expenses') }}
    group by raw_key, record_key
),
files as (
    select raw_key, count(*) as match_count
    from {{ source('collections_ceap', 'source_files') }}
    group by raw_key
)
select i.id
from {{ ref('indicios') }} i
cross join unnest(i.evidence) as evidence(e)
left join expenses x on x.raw_key = e.raw_key and x.record_key = e.record_key
left join files f on f.raw_key = e.raw_key
where e.dataset is distinct from 'collections_ceap'
   or nullif(trim(e.raw_key), '') is null
   or nullif(trim(e.record_key), '') is null
   or x.match_count is distinct from 1
   or f.match_count is distinct from 1
   or x.politician_id is distinct from i.politician_id
