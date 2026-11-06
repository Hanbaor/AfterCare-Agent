"""Retain bounded provider diagnostics, without response bodies or credentials."""
from alembic import op
revision = "011"
down_revision = "010"

def upgrade():
    op.execute("ALTER TABLE usage_attempt ADD COLUMN http_status integer")
    op.execute("ALTER TABLE usage_attempt ADD COLUMN limit_type text")

def downgrade():
    op.drop_column("usage_attempt", "limit_type")
    op.drop_column("usage_attempt", "http_status")

