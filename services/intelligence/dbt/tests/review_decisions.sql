-- A decision does not say its rule. With a current finding, the version of that rule is the limit; without one, the
-- highest version of all rules is.
with declared as (
    {{ declared_rules() }}
),
snapshot as (
    select
        d.*,
        count(*) over (partition by d.indicio_id) as copies,
        coalesce(r.version, (select max(version) from declared)) as latest_version
    from {{ source('review_decisions', 'decisions') }} d
    left join (select distinct id, rule_id from {{ ref('indicios') }}) i on i.id = d.indicio_id
    left join declared r on r.rule_id = i.rule_id
)
select indicio_id
from snapshot
where copies <> 1
   or indicio_id is null
   or not regexp_full_match(indicio_id, '[0-9a-f]{64}')
   or rule_version is null
   or rule_version not between 1 and latest_version
   or decision is null
   or decision not in ('REVIEW_DECISION_CONFIRMED', 'REVIEW_DECISION_DISCARDED')
   or not regexp_full_match(decided_at, '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?Z')
   or try_cast(decided_at as timestamp) is null
