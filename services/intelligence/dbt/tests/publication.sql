{% set rule = 'model.rapadura_intelligence.rule_ceap_invalid_supplier_document' %}
{% set version = graph.nodes[rule].config.meta.version if execute else 0 %}

select i.id
from {{ ref('indicios') }} i
left join {{ ref('politicians') }} p using (politician_id)
left join {{ source('review_decisions', 'decisions') }} d on d.indicio_id = i.id
where p.politician_id is null
   or not starts_with(i.politician_id, 'camara:')
   or i.match_basis is distinct from 'DIRECT_ID'
   or i.rule_id is distinct from 'ceap_invalid_supplier_document'
   or i.rule_version is distinct from {{ version }}
   or i.severity is distinct from 'LOW'
   or coalesce(len(i.evidence), 0) = 0
   or i.needs_rereview is distinct from (d.indicio_id is not null and d.rule_version < {{ version }})
   or i.id is null
union all
select id from {{ ref('indicios') }}
group by id having count(*) > 1
union all
select 'invalid rule version' where {{ version }} < 1
