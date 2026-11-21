#!/bin/sh
# Rebuild hospital_db from scratch: tables, then demo data.
# Usage (from the project folder):  sh db/reset.sh
set -e
export PGOPTIONS='-c client_min_messages=warning'
cd "$(dirname "$0")"        # run from the db/ folder, wherever you call it from
DB="${1:-hospital_db}"
 
dropdb --if-exists "$DB"
createdb "$DB"
psql -q -v ON_ERROR_STOP=1 -d "$DB" -f hospital_db.sql
psql -q -v ON_ERROR_STOP=1 -d "$DB" -f seed.sql
python3 encrypt_seed.py "$DB"
echo "$DB is ready (demo password: demo1234)"