{# The digits of a CPF or CNPJ, without the usual separators. Any other character stays, so it never passes for one. #}
{% macro document_digits(column) -%}
translate({{ column }}, ' ./-', '')
{%- endmacro %}
