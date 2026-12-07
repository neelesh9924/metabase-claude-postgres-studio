select payment as "Payment", orders as "Orders"
from (values ('Card', 3900), ('Cash', 1700), ('Online', 1250)) as t(payment, orders)
order by 2 desc
