select distinct politician_id
from {{ ref('indicios') }}
