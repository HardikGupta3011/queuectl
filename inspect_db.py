import db
db.init_db()
print("DB path:", getattr(db, "DB_PATH", "unknown"))
jobs = db.list_jobs()
print("Jobs count:", len(jobs))
for j in jobs:
    print("JOB:", j["id"], j["state"], "attempts=", j["attempts"], "run_at=", j["run_at"], "priority=", j.get("priority"))
print("METRICS:", db.get_metrics())
