from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from danflow.config import settings  # noqa: E402
from danflow.models import Base  # noqa: E402

target_metadata = Base.metadata

if settings.has_db:
    # str(URL) masks the password as "***" — Alembic would then authenticate with literal asterisks.
    # render_as_string(hide_password=False) yields %-encoded credentials; ConfigParser treats "%"
    # as interpolation unless escaped as "%%" (see Alembic set_main_option docs).
    _url = settings.database_url_sync.render_as_string(hide_password=False)
    config.set_main_option("sqlalchemy.url", _url.replace("%", "%%"))


def run_migrations_offline():
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
