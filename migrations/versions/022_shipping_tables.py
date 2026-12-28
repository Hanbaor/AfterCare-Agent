"""Create buyer shipping address book and shipment tracking event tables."""

from alembic import op

revision = "022"
down_revision = "021"


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS shipping_address (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            label text NOT NULL DEFAULT '常用',
            receiver_name text NOT NULL,
            receiver_phone text NOT NULL,
            province text NOT NULL DEFAULT '',
            city text NOT NULL DEFAULT '',
            district text NOT NULL DEFAULT '',
            detail text NOT NULL,
            is_default boolean NOT NULL DEFAULT false,
            created timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS shipping_address_owner_idx
            ON shipping_address(owner, is_default DESC, created DESC);
        CREATE TABLE IF NOT EXISTS shipment_event (
            id bigserial PRIMARY KEY,
            order_id bigint NOT NULL,
            store_id text,
            carrier text NOT NULL DEFAULT '',
            tracking_no text NOT NULL DEFAULT '',
            stage text NOT NULL,
            location text NOT NULL DEFAULT '',
            description text NOT NULL,
            created timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS shipment_event_order_idx
            ON shipment_event(order_id, created ASC, id ASC);
    """)


def downgrade():
    op.execute("""
        DROP TABLE IF EXISTS shipment_event;
        DROP TABLE IF EXISTS shipping_address;
    """)
