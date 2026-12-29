{% set rule = {'rule_id': 'ceap_invalid_supplier_document', 'version': 2, 'severity': 'LOW'} %}
{{ config(meta=rule) }}

with normalized as (
    select
        politician_id, citation,
        {{ document_digits('supplier_document') }} as document
    from {{ ref('int_ceap_expenses') }}
),
eligible as (
    select
        *,
        length(document) = 11 as is_cpf,
        list_transform(string_split(document, ''), lambda d: cast(d as integer)) as digits
    from normalized
    where regexp_full_match(document, '[0-9]{11}|[0-9]{14}')
      and not regexp_full_match(document, '0+')
      -- Codes the source uses for its own services (internal phone, post office, foreign supplier). A real CNPJ has
      -- a branch number, from 0001, in the last four of these twelve digits.
      and not regexp_full_match(document, '0{12}[0-9]{2}')
),
remainders as (
    -- The second product can use the supplied first digit: a mismatch there already qualifies.
    select
        *,
        case when is_cpf then list_inner_product(digits[:9], [10,9,8,7,6,5,4,3,2])
             else list_inner_product(digits[:12], [5,4,3,2,9,8,7,6,5,4,3,2])
        end % 11 as first_remainder,
        case when is_cpf then list_inner_product(digits[:10], [11,10,9,8,7,6,5,4,3,2])
             else list_inner_product(digits[:13], [6,5,4,3,2,9,8,7,6,5,4,3,2])
        end % 11 as second_remainder
    from eligible
)
select
    politician_id,
    '{{ rule.rule_id }}' as rule_id,
    {{ rule.version }} as rule_version,
    '{{ rule.severity }}' as severity,
    [citation] as evidence,
    'DIRECT_ID' as match_basis,
    [citation.record_key] as identity_keys,
    null as link
from remainders
where digits[-2] <> case when first_remainder < 2 then 0 else 11 - first_remainder end
   or digits[-1] <> case when second_remainder < 2 then 0 else 11 - second_remainder end
