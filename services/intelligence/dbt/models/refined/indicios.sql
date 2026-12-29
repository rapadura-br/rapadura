with candidates as (
    {{ rule_candidates() }}
),
grounded as (
    select
        {{ indicio_id('rule_id', 'politician_id', 'identity_keys') }} as id,
        politician_id, rule_id, rule_version, severity, evidence, match_basis, link
    from candidates
    where match_basis = 'DIRECT_ID'
      and politician_id is not null
      and len(evidence) > 0
)
select
    grounded.* exclude (link),
    coalesce(decisions.rule_version < grounded.rule_version, false) as needs_rereview,
    grounded.link
from grounded
left join {{ source('review_decisions', 'decisions') }} as decisions
    on grounded.id = decisions.indicio_id
