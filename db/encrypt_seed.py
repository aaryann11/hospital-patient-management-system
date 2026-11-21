"""Encrypt the sensitive columns of rows the .sql seed files inserted as plain text.

reset.sh runs this after seed.sql. After loading seed_large.sql, run it by hand:
    python3 db/encrypt_seed.py hospital_db
Values that are already encrypted are skipped, so running it twice is safe."""
import os
import sys

import psycopg
from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from psycopg import sql

# (table, primary key, column to encrypt)
COLUMNS = [
    ("patients", "patient_id", "contact"),
    ("consultations", "consultation_id", "diagnosis"),
]

# reads FERNET_KEY from the project's .env
load_dotenv()  
fernet = Fernet(os.environ["FERNET_KEY"])


def is_encrypted(value):
    try:
        fernet.decrypt(value.encode())
        return True
    except InvalidToken:
        return False


def main(database):
    with psycopg.connect(dbname=database) as conn:
        for table, key, column in COLUMNS:
            names = {"table": sql.Identifier(table), "key": sql.Identifier(key), "col": sql.Identifier(column)}
            select = sql.SQL("SELECT {key}, {col} FROM {table} WHERE {col} IS NOT NULL").format(**names)
            update = sql.SQL("UPDATE {table} SET {col} = %s WHERE {key} = %s").format(**names)
            for row_id, value in conn.execute(select).fetchall():
                if not is_encrypted(value):
                    conn.execute(update, (fernet.encrypt(value.encode()).decode(), row_id))
    # leaving the "with" block commits everything in one go


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "hospital_db")