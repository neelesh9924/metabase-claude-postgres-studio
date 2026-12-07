select d::date as "Day",
       (190 + 36 * sin(extract(doy from d) / 3.0) + 6 * extract(dow from d))::int as "Orders"
from generate_series(current_date - 29, current_date, interval '1 day') as d
order by 1
