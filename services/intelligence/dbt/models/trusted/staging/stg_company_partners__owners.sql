-- Partners and holders of a company. Directors, administrators and board members do not own it (LS-REQ-08).
select
    p.company_root,
    p.name_key,
    p.person_key,
    p.start_date,
    f.sha256 as source_sha256,
    p.source_line
from {{ source('company_partners', 'partners') }} p
left join {{ source('company_partners', 'partner_files') }} f on f.file_name = p.source_file
where p.qualification_code in ('22', '23', '24', '25', '26', '28', '29', '30', '37', '38', '47', '48', '49', '65')
