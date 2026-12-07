select d::date as "Day",
       (268 - 6 * (extract(day from d)::int % 5)) as "Cakes sold"
from generate_series(current_date - 6, current_date, interval '1 day') as d
order by 1
