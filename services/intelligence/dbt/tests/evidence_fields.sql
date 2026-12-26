-- A citation shows only what its own expense says, and nothing that names a person (INV-6). evidence_origin checks that the
-- expense exists, once, for the same deputy.
with cited as (
    select i.id, e
    from {{ ref('indicios') }} i
    cross join unnest(i.evidence) as evidence(e)
),
compared as (
    select
        c.id,
        bool_or(
            c.e.document_value_cents is not distinct from x.document_value_cents
            and coalesce(c.e.issue_date = x.issue_date, true)
            and coalesce(c.e.document_url = trim(x.document_url), true)
            and coalesce(c.e.supplier_name = trim(x.supplier_name), true)
            and c.e.supplier_is_individual is not distinct from case
                when regexp_full_match(x.supplier_document, '([ ./-]*[0-9]){11}[ ./-]*') then true
                when regexp_full_match(x.supplier_document, '([ ./-]*[0-9]){14}[ ./-]*') then false
            end
        ) as same_expense
    from cited c
    join {{ source('collections_ceap', 'expenses') }} x on x.raw_key = c.e.raw_key and x.record_key = c.e.record_key
    group by c.id, c.e
)
select id from compared where not same_expense
union all
select id from cited
where (e.supplier_name is not null and e.supplier_is_individual is distinct from false)
   or regexp_matches(e.supplier_name, '([0-9][ ./-]*){11}')
   or not starts_with(e.document_url, 'https://www.camara.leg.br/')
