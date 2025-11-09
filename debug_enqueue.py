import queuectl, db
from types import SimpleNamespace
db.init_db()
print("DEBUG: calling cmd_enqueue() now")
ns = SimpleNamespace(raw="echo Hello QueueCTL (debug)", id=None, max_retries=None, timeout=5, priority=3)
queuectl.cmd_enqueue(ns)
print("DEBUG: cmd_enqueue() returned")
