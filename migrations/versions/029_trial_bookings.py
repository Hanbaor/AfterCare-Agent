"""Add O2O in-store musical instrument trial bookings table."""

from alembic import op

revision = "029"
down_revision = "028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS store_trial_booking (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            buyer_owner TEXT NOT NULL,
            merchant_owner TEXT NOT NULL,
            store_id TEXT NOT NULL DEFAULT '',
            store_name TEXT NOT NULL DEFAULT '',
            store_address TEXT NOT NULL DEFAULT '',
            product_id BIGINT NOT NULL,
            product_name TEXT NOT NULL DEFAULT '',
            preferred_date TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            buyer_phone TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'CONFIRMED',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS idx_trial_buyer_created
            ON store_trial_booking(buyer_owner, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_trial_merchant_created
            ON store_trial_booking(merchant_owner, created_at DESC);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS store_trial_booking;")
