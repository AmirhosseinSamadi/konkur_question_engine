from alembic import context

from konkur.core.config import Settings
from konkur.db.models import Base
from konkur.db.session import make_engine

config = context.config
target_metadata = Base.metadata
# Programmatic tests can set a URL without touching process environment.
url = config.attributes.get("database_url") or Settings().database_url

if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
