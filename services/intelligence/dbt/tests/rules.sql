-- The published list and the models in models/rules are the same, and each model declares a usable rule (AD-20).
with declared as (
    {{ declared_rules() }}
),
listed(rule_id) as (
    values {% for rule_id in var('rules') %}('{{ rule_id }}'){{ ',' if not loop.last }}{% endfor %}
)
select coalesce(l.rule_id, d.model) as rule
from declared d
full join listed l on d.model = 'rule_' || l.rule_id
where d.model is null
   or l.rule_id is null
   or d.rule_id is distinct from l.rule_id
   or coalesce(d.version, 0) < 1
   or d.severity is distinct from 'LOW'
union all
select rule_id from listed group by rule_id having count(*) > 1
