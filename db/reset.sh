#!/bin/sh
# Rebuild hospital_db from scratch: tables, then demo data.
# Usage (from the project folder):  sh db/reset.sh
set -e
export PGOPTIONS='-c client_min_messages=warning'
cd "$(dirname "$0")"        # run from the db/ folder, wherever you call it from
 
dropdb --if-exists hospital_db
createdb hospital_db
psql -q -v ON_ERROR_STOP=1 -d hospital_db -f hospital_db.sql
psql -q -v ON_ERROR_STOP=1 -d hospital_db -f seed.sql
echo "hospital_db is ready (demo password: demo1234)"