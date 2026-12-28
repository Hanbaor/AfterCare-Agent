"""Add merchant pickup address columns and buyer product reviews table."""

from alembic import op

revision = "023"
down_revision = "022"


def upgrade():
    op.execute("""
        ALTER TABLE merchant_store
            ADD COLUMN IF NOT EXISTS pickup_address text NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS pickup_city text NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS pickup_location text NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS pickup_hours text NOT NULL DEFAULT '',
            ADD COLUMN IF NOT EXISTS pickup_phone text NOT NULL DEFAULT '';

        CREATE TABLE IF NOT EXISTS product_review (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            product_id bigint NOT NULL,
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
            variant_label text NOT NULL DEFAULT '',
            comment text NOT NULL,
            verified_purchase boolean NOT NULL DEFAULT false,
            created timestamptz NOT NULL DEFAULT now(),
            UNIQUE (product_id, owner)
        );
        CREATE INDEX IF NOT EXISTS product_review_product_idx
            ON product_review(product_id, created DESC);
    """)


def downgrade():
    op.execute("""
        DROP TABLE IF EXISTS product_review;
        ALTER TABLE merchant_store
            DROP COLUMN IF EXISTS pickup_phone,
            DROP COLUMN IF EXISTS pickup_hours,
            DROP COLUMN IF EXISTS pickup_location,
            DROP COLUMN IF EXISTS pickup_city,
            DROP COLUMN IF EXISTS pickup_address;
    """)
