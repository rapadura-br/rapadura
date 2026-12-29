{# The digits of a CPF or CNPJ, without the usual separators. Any other character stays, so it never passes for one. #}
{% macro document_digits(column) -%}
translate({{ column }}, ' ./-', '')
{%- endmacro %}

{# What tells one supplier from another: the CPF, or the first 8 characters of the CNPJ, shared by its branches. Null for
   anything else, such as the codes the source uses for its own services, whose first digits are the ones of a bank. #}
{% macro supplier_key(column) -%}
case
    when regexp_full_match({{ document_digits(column) }}, '0*|0{12}[0-9]{2}') then null
    when regexp_full_match({{ document_digits(column) }}, '[0-9]{11}') then {{ document_digits(column) }}
    when regexp_full_match({{ document_digits(column) }}, '[0-9A-Z]{12}[0-9]{2}') then left({{ document_digits(column) }}, 8)
end
{%- endmacro %}

{# A name in capital letters, without accents, digits or punctuation. #}
{% macro plain_name(column) -%}
trim(regexp_replace(upper(strip_accents(coalesce({{ column }}, ''))), '[^A-Z]+', ' ', 'g'))
{%- endmacro %}
