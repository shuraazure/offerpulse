select
    creator_code,
    creator_handle,
    platform,
    tier,
    cast(commission_rate as double) as commission_rate,
    hook_style
from {{ source('offerpulse_raw', 'raw_creators') }}
