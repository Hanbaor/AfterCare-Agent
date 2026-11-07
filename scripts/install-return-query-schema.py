"""Repeatable read-query indexes for the existing mall schema; no business rows change."""

from aftercare.dataset import connect

with connect() as c, c.cursor() as q:
    for table, name, columns in (
        ("oms_order", "ac_order_member_query", "member_id,id"),
        ("oms_order_return_apply", "ac_return_order_query", "order_id,id"),
    ):
        q.execute(
            "SELECT count(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name=%s AND index_name=%s",
            (table, name),
        )
        if not q.fetchone()[0]:
            q.execute(f"ALTER TABLE {table} ADD INDEX {name}({columns})")
    c.commit()
print("return query indexes ready")
