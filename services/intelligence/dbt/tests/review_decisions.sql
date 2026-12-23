{% set rule = 'model.rapadura_intelligence.rule_ceap_invalid_supplier_document' %}
{% set version = graph.nodes[rule].config.meta.version if execute else 0 %}

-- The single rule's version applies even when there are no current findings.
with snapshot as (
    select *, count(*) over (partition by indicio_id) as copies
    from {{ source('review_decisions', 'decisions') }}
)
select indicio_id
from snapshot
where copies <> 1
   or indicio_id is null
   or not regexp_full_match(indicio_id, '[0-9a-f]{64}')
   or rule_version is null
   or rule_version not between 1 and {{ version }}
   or decision is null
   or decision not in ('REVIEW_DECISION_CONFIRMED', 'REVIEW_DECISION_DISCARDED')
   or not regexp_full_match(decided_at, '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?Z')
   or try_cast(decided_at as timestamp) is null
