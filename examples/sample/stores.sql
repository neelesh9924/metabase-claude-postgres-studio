select store as "Store", opened as "Opened", orders as "Orders", round(orders * 42.5) as "Revenue"
from (values ('Old Town', date '2016-03-12', 1920), ('Hillside', date '2018-09-01', 1530), ('Riverside', date '2020-05-23', 1240),
             ('Market Street', date '2021-11-06', 960), ('Lakeside', date '2023-02-18', 720), ('Park Lane', date '2024-08-30', 480)) as t(store, opened, orders)
order by 3 desc
