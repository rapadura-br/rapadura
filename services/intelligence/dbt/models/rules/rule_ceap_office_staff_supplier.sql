-- The owner of the supplier has the same full name as someone who worked in the office of the deputy on the date of the
-- expense, or up to six months before it (Ato da Mesa 43/2009, art. 4, par. 13, I). It may be a namesake.
{% set rule = {'rule_id': 'ceap_office_staff_supplier', 'version': 1, 'severity': 'LOW'} %}
{{ config(meta=rule) }}

with matches as (
    select
        e.*,
        -- The public evidence must not name the person through the supplier, on any expense (LS-REQ-16, LS-REQ-24).
        bool_or(
            o.is_one_person
            or contains(
                ' ' || {{ plain_name('e.supplier_name') }} || ' ', ' ' || {{ plain_name('s.staff_name') }} || ' '
            )
        ) over (partition by e.politician_id, e.supplier_key) as is_one_person,
        o.starts_on as owner_since,
        o.source_sha256 as owner_sha256,
        o.source_line as owner_line,
        s.name_key,
        s.staff_name,
        s.starts_on as staff_since,
        s.ends_on as staff_until,
        s.source_sha256 as staff_sha256,
        s.source_line as staff_line
    from {{ ref('int_ceap_expenses') }} e
    join {{ ref('int_supplier_owners') }} o using (supplier_key)
    join {{ ref('stg_office_staff__periods') }} s on s.politician_id = e.politician_id and s.name_key = o.name_key
    where e.document_value_cents > 0
      -- Phone bills come in the name of the staff.
      and e.subquota_number <> 10
      and e.citation.issue_date >= coalesce(o.starts_on, e.citation.issue_date)
      and e.citation.issue_date >= s.starts_on
      and (s.ends_on is null or cast(e.citation.issue_date as date) <= cast(s.ends_on as date) + interval 6 month)
),
expenses as (
    select distinct
        politician_id, supplier_key, record_key, coalesce(nullif(document_id, ''), record_key) as document_id,
        document_value_cents, disallowed_value_cents,
        supplier_document, supplier_name, is_one_person,
        case when is_one_person then struct_update(citation, supplier_name := cast(null as varchar)) else citation end
            as citation
    from matches
),
documents as (
    select politician_id, supplier_key, max(document_value_cents) - max(disallowed_value_cents) as value_cents
    from expenses
    group by politician_id, supplier_key, document_id
),
totals as (
    select politician_id, supplier_key, cast(sum(value_cents) as bigint) as total_cents
    from documents
    group by all
),
suppliers as (
    select
        politician_id,
        supplier_key,
        list(citation order by citation.issue_date, record_key) as evidence,
        arg_min(record_key, (citation.issue_date, record_key)) as first_key,
        bool_or(is_one_person) as is_one_person,
        arg_max({{ document_digits('supplier_document') }}, (citation.issue_date, record_key)) as document,
        arg_max(supplier_name, (citation.issue_date, record_key)) as name
    from expenses
    group by politician_id, supplier_key
),
records as (
    select distinct politician_id, supplier_key, name_key, 'office_staff' as dataset, staff_sha256 as source_sha256,
        staff_line as source_line, staff_since as starts_on, staff_until as ends_on
    from matches
    union all
    select distinct politician_id, supplier_key, name_key, 'company_partners', owner_sha256, owner_line, owner_since, null
    from matches
    where owner_sha256 is not null
),
people as (
    select
        r.politician_id,
        r.supplier_key,
        struct_pack(
            name := any_value(n.name),
            records := list(
                struct_pack(
                    dataset := r.dataset, source_sha256 := r.source_sha256, source_line := r.source_line,
                    starts_on := r.starts_on, ends_on := r.ends_on
                )
                order by r.dataset, r.starts_on, r.source_sha256, r.source_line
            )
        ) as person
    from records r
    join (select politician_id, name_key, min(staff_name) as name from matches group by all) n
        using (politician_id, name_key)
    group by r.politician_id, r.supplier_key, r.name_key
)
select
    s.politician_id,
    '{{ rule.rule_id }}' as rule_id,
    {{ rule.version }} as rule_version,
    '{{ rule.severity }}' as severity,
    s.evidence,
    'DIRECT_ID' as match_basis,
    [s.first_key] as identity_keys,
    struct_pack(
        suppliers := [struct_pack(
            cnpj := case when length(s.document) = 14 then s.document end,
            name := case when not regexp_matches(s.name, '([0-9][ ./-]*){11}') then s.name end,
            is_one_person := s.is_one_person,
            total_cents := t.total_cents
        )],
        people := (
            select list(p.person order by p.person.name)
            from people p
            where p.politician_id = s.politician_id and p.supplier_key = s.supplier_key
        )
    ) as link
from suppliers s
join totals t using (politician_id, supplier_key)
