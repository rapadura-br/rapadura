-- A link names at least one supplier and one person, each person with an exact record of the source, and no CPF (INV-1,
-- LS-REQ-07).
with links as (
    select id, link from {{ ref('indicios') }} where link is not null
),
suppliers as (
    select id, s from links cross join unnest(link.suppliers) as suppliers(s)
),
people as (
    select id, p from links cross join unnest(link.people) as people(p)
),
records as (
    select people.id, r from people cross join unnest(p.records) as records(r)
),
known as (
    select 'office_staff' as dataset, source_sha256, source_line, 1 as found
    from {{ source('office_staff', 'staff_members') }}
    union all
    select 'company_partners', f.sha256, p.source_line, 1
    from {{ source('company_partners', 'partners') }} p
    join {{ source('company_partners', 'partner_files') }} f on f.file_name = p.source_file
)
select id from links where coalesce(len(link.suppliers), 0) = 0 or coalesce(len(link.people), 0) = 0
union all
select id from suppliers
where not coalesce(regexp_full_match(s.cnpj, '[0-9A-Z]{12}[0-9]{2}'), true)
   or regexp_matches(s.name, '([0-9][ ./-]*){11}')
   or s.is_one_person is null
   or s.total_cents is null
union all
select id from people where trim(coalesce(p.name, '')) = '' or coalesce(len(p.records), 0) = 0
union all
-- A company with partners on record needs the line of the partner, not only the one of the office.
select id
from (
    select links.id, p.records as records, bool_and(s.is_one_person) as one_person
    from links
    cross join unnest(link.people) as people(p)
    cross join unnest(link.suppliers) as suppliers(s)
    group by links.id, p
)
where not one_person
  and not list_contains(list_transform(records, lambda r: r.dataset), 'company_partners')
union all
select records.id
from records
left join known k on k.dataset = r.dataset and k.source_sha256 = r.source_sha256 and k.source_line = r.source_line
where k.dataset is null
