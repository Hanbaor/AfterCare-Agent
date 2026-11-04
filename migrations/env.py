from alembic import context
from sqlalchemy import create_engine
from aftercare.config import dsn

with create_engine(
    dsn().replace("postgresql:", "postgresql+psycopg:")
).begin() as connection:
    context.configure(connection=connection)
    context.run_migrations()
