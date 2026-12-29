-- Time each person worked in the office of a deputy, by what the files show (LS-REQ-09). The start is the appointment, not
-- the first record of the person in the Câmara, which may be from another place. The end is the last file with them.
select
    'camara:' || deputy_registration_id as politician_id,
    staff_name,
    name_key,
    least(appointed_on, first_seen_on) as starts_on,
    case when last_seen_on < (select max(file_date) from {{ source('office_staff', 'staff_files') }}) then last_seen_on end
        as ends_on,
    source_sha256,
    source_line
from {{ source('office_staff', 'staff_members') }}
-- One name alone says too little.
where regexp_matches(trim(staff_name), '[^ ] +[^ ]')
