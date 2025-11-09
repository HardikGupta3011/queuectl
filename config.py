from db import get_conn
def get_config(key: str, default=None):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT value FROM config WHERE key=?", (key,))
        r = cur.fetchone()
        return r[0] if r else default
def set_config(key: str, value: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO config (key,value) VALUES (?,?)", (key, str(value)))
        conn.commit()
