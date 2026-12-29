-- The keys behind the id are distinct and belong to the evidence of the same finding (AD-19).
with candidates as (
    {{ rule_candidates() }}
)
select rule_id, politician_id
from candidates
where match_basis = 'DIRECT_ID'
  and politician_id is not null
  and len(evidence) > 0
  and (
      coalesce(len(identity_keys), 0) = 0
      or len(list_distinct(identity_keys)) <> len(identity_keys)
      or not list_has_all(list_transform(evidence, lambda e: e.record_key), identity_keys)
  )
