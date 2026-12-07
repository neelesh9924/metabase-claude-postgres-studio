select cake as "Cake", orders as "Orders"
from (values ('Chocolate fudge', 1840), ('Red velvet', 1120), ('Lemon drizzle', 990),
             ('Carrot', 870), ('Cheesecake', 760), ('Black forest', 610)) as t(cake, orders)
order by 2 desc
