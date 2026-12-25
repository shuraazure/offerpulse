{% macro epoch_seconds(ts_expr) -%}
  {%- if target.type == 'databricks' -%}
    unix_timestamp(cast({{ ts_expr }} as timestamp))
  {%- else -%}
    epoch(cast({{ ts_expr }} as timestamp))
  {%- endif -%}
{%- endmacro %}

{% macro diff_seconds(start_ts, end_ts) -%}
  (({{ epoch_seconds(end_ts) }}) - ({{ epoch_seconds(start_ts) }}))
{%- endmacro %}

{% macro diff_minutes(start_ts, end_ts) -%}
  (({{ epoch_seconds(end_ts) }}) - ({{ epoch_seconds(start_ts) }})) / 60.0
{%- endmacro %}

{% macro diff_hours(start_ts, end_ts) -%}
  (({{ epoch_seconds(end_ts) }}) - ({{ epoch_seconds(start_ts) }})) / 3600.0
{%- endmacro %}

{% macro approx_quantile(col_expr, q) -%}
  {%- if target.type == 'databricks' -%}
    percentile_approx({{ col_expr }}, {{ q }})
  {%- else -%}
    quantile_cont({{ col_expr }}, {{ q }})
  {%- endif -%}
{%- endmacro %}

{% macro last_by_ts(val_expr, ts_expr) -%}
  {%- if target.type == 'databricks' -%}
    max_by({{ val_expr }}, {{ ts_expr }})
  {%- else -%}
    arg_max({{ val_expr }}, {{ ts_expr }})
  {%- endif -%}
{%- endmacro %}

{% macro days_ago_expr(ts_expr, n_days) -%}
  {%- if target.type == 'databricks' -%}
    ({{ ts_expr }} - interval {{ n_days }} days)
  {%- else -%}
    ({{ ts_expr }} - interval '{{ n_days }} days')
  {%- endif -%}
{%- endmacro %}

{% macro hours_ago_expr(ts_expr, n_hours) -%}
  {%- if target.type == 'databricks' -%}
    ({{ ts_expr }} - interval {{ n_hours }} hours)
  {%- else -%}
    ({{ ts_expr }} - interval '{{ n_hours }} hours')
  {%- endif -%}
{%- endmacro %}

{% macro safe_divide(numerator, denominator) -%}
  case
    when coalesce(cast({{ denominator }} as double), 0.0) = 0.0 then 0.0
    else cast({{ numerator }} as double) / cast({{ denominator }} as double)
  end
{%- endmacro %}

{% macro as_string(expr) -%}
  {%- if target.type == 'databricks' -%}
    cast({{ expr }} as string)
  {%- else -%}
    cast({{ expr }} as varchar)
  {%- endif -%}
{%- endmacro %}
