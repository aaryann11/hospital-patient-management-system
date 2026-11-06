#Database connection
import psycopg
from flask import current_app, g
from psycopg.rows import dict_row

def get_db():
    #Open db connection the first time it needs one, then reuse it.
    if 'db' not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"], row_factory=dict_row)
    return g.db

def close_db(error=None):
    #Run at the end of every request, uncommitted changes are discarded.
    db = g.pop("db", None)
    if db is not None:
        db.close()

def query_one(sql, params=()):
    #get first matching record
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()

def query_all(sql, params=()):
    #get all matching records
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()

def init_app(app):
    if not app.config.get("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL missing: add it to .env (see .env.example)")
    app.teardown_appcontext(close_db)