"""Public historical research corpus, independent of demonstration member ownership."""

from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS retail_research")
    op.execute("""CREATE TABLE retail_research.uci_transaction (
        source_sha text NOT NULL,line_no integer NOT NULL,invoice text,stock_code text,description text,
        quantity integer,invoice_at timestamp,unit_price_gbp numeric,customer_code text,country text,
        PRIMARY KEY(source_sha,line_no))""")
    op.execute(
        "CREATE INDEX uci_invoice_idx ON retail_research.uci_transaction(source_sha,invoice)"
    )


def downgrade():
    raise RuntimeError("不自动删除已导入的研究数据")
