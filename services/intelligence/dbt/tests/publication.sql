with declared as (
    {{ declared_rules() }}
)
select i.id
from {{ ref('indicios') }} i
left join declared r using (rule_id)
left join {{ ref('politicians') }} p using (politician_id)
left join {{ source('review_decisions', 'decisions') }} d on d.indicio_id = i.id
where p.politician_id is null
   or not starts_with(i.politician_id, 'camara:')
   or i.match_basis is distinct from 'DIRECT_ID'
   or r.rule_id is null
   or i.rule_version is distinct from r.version
   or i.severity is distinct from r.severity
   or coalesce(len(i.evidence), 0) = 0
   or i.needs_rereview is distinct from (d.indicio_id is not null and d.rule_version < r.version)
   or i.id is null
union all
select id from {{ ref('indicios') }}
group by id having count(*) > 1
