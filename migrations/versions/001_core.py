from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE EXTENSION IF NOT EXISTS vector;
    CREATE TABLE account (name text PRIMARY KEY, password text NOT NULL, role text NOT NULL, active boolean NOT NULL DEFAULT true);
    CREATE TABLE binding (owner text REFERENCES account, shop text, member text NOT NULL, PRIMARY KEY(owner,shop), UNIQUE(shop,member));
    CREATE TABLE session (digest text PRIMARY KEY, owner text REFERENCES account, shop text NOT NULL, csrf text NOT NULL, expires timestamptz NOT NULL);
    CREATE TABLE guard (shop text, member text, item text, PRIMARY KEY(shop,member,item));
    CREATE TABLE action (id uuid PRIMARY KEY, owner text NOT NULL, shop text NOT NULL, member text NOT NULL, item text NOT NULL,
      version int NOT NULL, hash text NOT NULL, proposal jsonb NOT NULL, state text NOT NULL, expires timestamptz NOT NULL,
      approved_by text, approved_at timestamptz, approved_hash text, approved_version int,
      application text, attempts int NOT NULL DEFAULT 0, lease timestamptz, created timestamptz NOT NULL DEFAULT now(),
      UNIQUE(shop,member,item,version));
    CREATE TABLE ticket (id uuid PRIMARY KEY, owner text NOT NULL, shop text NOT NULL, subject text NOT NULL, facts jsonb NOT NULL,
      status text NOT NULL DEFAULT 'OPEN', note text NOT NULL DEFAULT '', created timestamptz NOT NULL DEFAULT now());
    CREATE TABLE chat (id uuid PRIMARY KEY, owner text NOT NULL, shop text NOT NULL, title text NOT NULL, created timestamptz NOT NULL DEFAULT now());
    CREATE TABLE job (id uuid PRIMARY KEY, chat uuid REFERENCES chat, input text NOT NULL, state text NOT NULL DEFAULT 'READY', lease timestamptz,
      created timestamptz NOT NULL DEFAULT now());
    CREATE TABLE event (id bigserial PRIMARY KEY, owner text NOT NULL, shop text NOT NULL, chat uuid REFERENCES chat, kind text NOT NULL, body jsonb NOT NULL, created timestamptz NOT NULL DEFAULT now());
    CREATE TABLE policy (shop text, version text, clause text, category text NOT NULL, doc text NOT NULL, title text NOT NULL, body text NOT NULL,
      since date NOT NULL, until_date date NOT NULL, terms text[] NOT NULL, embedding vector(512) NOT NULL, PRIMARY KEY(shop,version,clause));
    CREATE TABLE model_budget (campaign text PRIMARY KEY, attempts int NOT NULL DEFAULT 0, tokens int NOT NULL DEFAULT 0);
    """)


def downgrade():
    raise RuntimeError("此迁移包含业务记录，不提供破坏性自动回退")
