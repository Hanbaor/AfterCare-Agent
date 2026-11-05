"""Private image evidence for authenticated service conversations."""

from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    op.execute("""
    CREATE TABLE ticket_media(
        id uuid PRIMARY KEY, ticket uuid NOT NULL REFERENCES ticket,
        owner text NOT NULL, shop text NOT NULL, name text NOT NULL,
        sha256 text NOT NULL, mime text NOT NULL CHECK(mime IN ('image/png','image/jpeg','image/webp')),
        width integer NOT NULL CHECK(width>0), height integer NOT NULL CHECK(height>0),
        size integer NOT NULL CHECK(size>0 AND size<=3145728),
        content bytea NOT NULL, created timestamptz NOT NULL DEFAULT now(),
        UNIQUE(ticket,sha256), CHECK(octet_length(content)=size));
    CREATE INDEX ticket_media_owner_idx ON ticket_media(owner,shop);
    """)


def downgrade():
    raise RuntimeError("服务凭证不能通过自动回退删除")
