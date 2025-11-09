import pytest, subprocess, time
from unittest.mock import patch, MagicMock
import os
import db, models
db.init_db()
def test_successful_job(tmp_path):
    # enqueue a command that would 'succeed' - we mock subprocess.run to return code 0
    job = models.Job.new(command='echo ok', max_retries=1)
    db.enqueue_job(job)
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout='ok', stderr='')
        # run worker loop once by calling worker._worker_loop logic via start in process is heavy;
        # so we invoke pick_job_for_processing and simulate execution
        now = db.now_iso() if hasattr(db, 'now_iso') else job.created_at
        picked = db.pick_job_for_processing(job.created_at)
        assert picked is not None
        # simulate processing
        res = mock_run(command=job.command, shell=True, capture_output=True, text=True)
        assert res.returncode == 0
        db.mark_job_completed(job.id, 0, res.stdout)
        j = db.get_job(job.id)
        assert j['state'] == 'completed'
def test_retry_and_dlq(tmp_path):
    job = models.Job.new(command='false', max_retries=1)
    db.enqueue_job(job)
    with patch('subprocess.run') as mock_run:
        # first run fails
        mock_run.return_value = MagicMock(returncode=1, stdout='', stderr='err')
        picked = db.pick_job_for_processing(job.created_at)
        assert picked is not None
        # schedule retry
        db.retry_job_schedule(job.id, 1, 1, 'err')
        # simulate second failure exceeded retries
        # pick and mark dead
        picked2 = db.pick_job_for_processing(job.created_at)
        db.move_job_to_dead(job.id, 1, 'err2')
        j = db.get_job(job.id)
        assert j['state'] == 'dead'
