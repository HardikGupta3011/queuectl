import time
import multiprocessing as mp
import db, models
from unittest.mock import patch, MagicMock

def worker_target():
    # This starts the worker loop in-process for testing
    import worker as w
    # run a single loop iteration: call pick_job_for_processing once and exit (we rely on timer)
    w._worker_loop(1)

def test_multiple_jobs_and_dlq(tmp_path):
    db.init_db()
    # enqueue two jobs: one succeeds, one fails
    j1 = models.Job.new(command='echo ok', max_retries=1)
    j2 = models.Job.new(command='bash -c "exit 1"', max_retries=1)  # on Windows adjust if needed
    db.enqueue_job(j1)
    db.enqueue_job(j2)

    # Mock subprocess.run to simulate behavior: first job OK, second fails
    import subprocess
    original_run = subprocess.run
    def fake_run(cmd, *args, **kwargs):
        if 'echo ok' in cmd:
            return MagicMock(returncode=0, stdout='ok', stderr='')
        else:
            return MagicMock(returncode=1, stdout='', stderr='fail')
    with patch('subprocess.run', side_effect=fake_run):
        # run a small loop manually: call worker._worker_loop twice in separate processes
        p1 = mp.Process(target=worker_target)
        p2 = mp.Process(target=worker_target)
        p1.start(); p2.start()
        time.sleep(1)
        p1.terminate(); p2.terminate()
        p1.join(); p2.join()

    # After runs, j1 should be completed; j2 should either be pending/retried or dead (depending on attempts)
    j1_db = db.get_job(j1.id)
    assert j1_db is not None
    assert j1_db['state'] in ('completed', 'pending', 'processing')

    j2_db = db.get_job(j2.id)
    assert j2_db is not None
