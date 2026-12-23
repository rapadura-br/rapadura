{% macro indicio_id(rule_id, politician_id, record_keys) -%}
sha256({{ rule_id }} || '|' || {{ politician_id }} || '|' || array_to_string(
    list_transform(
        list_sort(list_transform({{ record_keys }}, lambda k: encode(k)), 'ASC'),
        lambda b: decode(b)
    ), ','
))
{%- endmacro %}
