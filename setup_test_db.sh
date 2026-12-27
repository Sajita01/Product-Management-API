#!/usr/bin/env bash
# Creates a small PostgreSQL database on this computer, only for tests.
# It never connects to Supabase.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v pg_lsclusters >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y postgresql
fi
sudo service postgresql start
sleep 2

run() { (cd / && sudo -u postgres psql -v ON_ERROR_STOP=1 -Atq "$@"); }

# A random password that exists only on this computer
PASS=$(python3 -c "import secrets; print(secrets.token_hex(16))")

if [ -z "$(run -c "SELECT 1 FROM pg_roles WHERE rolname = 'product_test'")" ]; then
    run -c "CREATE ROLE product_test LOGIN"
fi
run -c "ALTER ROLE product_test PASSWORD '$PASS'"

if [ -z "$(run -c "SELECT 1 FROM pg_database WHERE datname = 'product_test'")" ]; then
    run -c "CREATE DATABASE product_test OWNER product_test"
fi

PORT=$(run -c "SHOW port")
echo "TEST_DATABASE_URL=postgresql+psycopg://product_test:$PASS@localhost:$PORT/product_test" > .env.test
chmod 600 .env.test
echo "Test database is ready."
