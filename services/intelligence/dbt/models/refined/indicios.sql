with grounded as (
    select
        {{ indicio_id('rule_id', 'politician_id', 'list_transform(evidence, lambda e: e.record_key)') }} as id,
        politician_id, rule_id, rule_version, severity, evidence, match_basis
    from {{ ref('rule_ceap_invalid_supplier_document') }}
    where match_basis = 'DIRECT_ID'
      and politician_id is not null
      and len(evidence) > 0
)
select
    grounded.*,
    coalesce(decisions.rule_version < grounded.rule_version, false) as needs_rereview
from grounded
left join (
    -- One row per Indício even if a snapshot repeats one; the snapshot contract (E03 D2) refuses duplicates.
    select indicio_id, max(rule_version) as rule_version
    from {{ source('review_decisions', 'decisions') }}
    group by indicio_id
) as decisions
    on grounded.id = decisions.indicio_id
