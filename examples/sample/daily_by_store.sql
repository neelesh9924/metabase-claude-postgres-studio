select d::date as "Day",
       s.store as "Store",
       (s.base + 9 * sin(extract(doy from d) / 2.0 + s.shift))::int as "Orders"
from generate_series(current_date - 13, current_date, interval '1 day') as d
cross join (values ('Old Town', 64, 0.0), ('Hillside', 52, 1.5), ('Riverside', 41, 3.0), ('Market Street', 33, 4.5)) as s(store, base, shift)
order by 1, 2
