"""Persist merchant product galleries and their web renditions."""

from alembic import op

revision = "021"
down_revision = "020"


def upgrade():
    op.execute("""
        CREATE TABLE product_image (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id uuid NOT NULL REFERENCES merchant_store(id) ON DELETE CASCADE,
            product_id bigint NOT NULL CHECK (product_id > 0),
            sha256 text NOT NULL,
            width integer NOT NULL CHECK (width BETWEEN 1 AND 1440),
            height integer NOT NULL CHECK (height BETWEEN 1 AND 1440),
            full_image bytea NOT NULL,
            thumbnail bytea NOT NULL,
            size integer GENERATED ALWAYS AS
                (octet_length(full_image) + octet_length(thumbnail)) STORED,
            featured boolean NOT NULL DEFAULT false,
            created timestamptz NOT NULL DEFAULT now(),
            UNIQUE (store_id, product_id, sha256)
        );
        CREATE INDEX product_image_lookup
            ON product_image(product_id, featured DESC, created, id);
        CREATE UNIQUE INDEX one_featured_product_image
            ON product_image(store_id, product_id) WHERE featured;
    """)


def downgrade():
    op.execute("DROP TABLE product_image")
