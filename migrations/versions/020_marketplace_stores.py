"""Allow multiple mall sellers while preserving the incumbent demo catalog."""

from alembic import op

revision = "020"
down_revision = "019"


def upgrade():
    op.execute("""
        ALTER TABLE merchant_store ADD COLUMN manages_legacy_catalog boolean NOT NULL DEFAULT false;
        UPDATE merchant_store SET manages_legacy_catalog=true WHERE shop='mall';
        ALTER TABLE merchant_store DROP CONSTRAINT merchant_store_shop_key;
        ALTER TABLE merchant_store ADD CONSTRAINT legacy_catalog_is_mall
            CHECK (NOT manages_legacy_catalog OR shop='mall');
        CREATE UNIQUE INDEX merchant_reference_connection ON merchant_store(shop) WHERE shop='reference';
        CREATE UNIQUE INDEX merchant_legacy_catalog ON merchant_store(shop) WHERE manages_legacy_catalog;
        ALTER TABLE action ADD COLUMN merchant_store_id uuid REFERENCES merchant_store(id) ON DELETE SET NULL;
        CREATE INDEX action_merchant_history ON action(merchant_store_id, created DESC);
    """)


def downgrade():
    op.execute("""
        ALTER TABLE action DROP COLUMN merchant_store_id;
        DROP INDEX merchant_reference_connection;
        DROP INDEX merchant_legacy_catalog;
        ALTER TABLE merchant_store DROP CONSTRAINT legacy_catalog_is_mall;
        ALTER TABLE merchant_store ADD CONSTRAINT merchant_store_shop_key UNIQUE (shop);
        ALTER TABLE merchant_store DROP COLUMN manages_legacy_catalog;
    """)
