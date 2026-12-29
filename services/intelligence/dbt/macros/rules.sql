{# The candidates of every published rule. `identity_keys` are the evidence record keys that name the finding: the id
   comes from them, so new evidence of the same finding keeps the id and its review (AD-19). They are not published.
   `link` names people and is only for the review screen; it is null for a rule that connects nobody (LS-REQ-16). #}
{% macro rule_candidates() -%}
{% for rule_id in var('rules') %}
select politician_id, rule_id, rule_version, severity, evidence, match_basis, identity_keys, link
from {{ ref('rule_' ~ rule_id) }}
{{ 'union all' if not loop.last }}
{% endfor %}
{%- endmacro %}

{# What each rule model declares in its meta, listed or not. #}
{% macro declared_rules() -%}
select * from (values
    {% for node in (graph.nodes.values() | selectattr('resource_type', 'equalto', 'model') if execute else [])
        if node.fqn[1] == 'rules' %}
    ('{{ node.name }}', '{{ node.config.meta.rule_id }}', {{ node.config.meta.version }}, '{{ node.config.meta.severity }}'),
    {% endfor %}
    (null, null, null, null)
) as declared(model, rule_id, version, severity)
where model is not null
{%- endmacro %}
