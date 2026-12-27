from alembic import command


def test_models_match_the_migrated_database(alembic_config):
    """Fails if a model was changed without writing a migration."""

    command.check(alembic_config)
