import time, subprocess, signal, multiprocessing as mp, os, traceback
from datetime import datetime
from db import pick_job_for_processing, mark_job_completed, move_job_to_dead, retry_job_schedule, inc_metric
from config import get_config
from utils import iso_now
_stop_event = mp.Event()
def _write_log(job_id: str, text: str):
    try:
        os.makedirs('logs', exist_ok=True)
        with open(os.path.join('logs', f'{job_id}.log'), 'a', encoding='utf-8') as f:
            f.write(text + "\n")
    except Exception:
        pass
def _worker_loop(worker_id: int):
    backoff_base = float(get_config("backoff_base", "2"))
    while not _stop_event.is_set():
        now_ts = iso_now()
        job = pick_job_for_processing(now_ts)
        if not job:
            time.sleep(0.5)
            continue
        job_id = job['id']; command = job['command']; attempts = job['attempts']; max_retries = job['max_retries']
        timeout = job.get('timeout') or None
        print(f"[w{worker_id}] picked job {job_id} attempts={attempts}/{max_retries} priority={job.get('priority')}")
        start = datetime.utcnow()
        try:
            proc = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)
            exit_code = proc.returncode
            output = proc.stdout + proc.stderr
        except subprocess.TimeoutExpired as te:
            exit_code = 2; output = f"TIMEOUT after {timeout}s"
        except Exception as e:
            exit_code = 1; output = f"EXCEPTION: {e}\n" + traceback.format_exc()
        runtime = (datetime.utcnow() - start).total_seconds()
        _write_log(job_id, f"[{datetime.utcnow().isoformat()}] exit={exit_code} runtime={runtime} output={output}")
        if exit_code == 0:
            mark_job_completed(job_id, exit_code, output, runtime_seconds=runtime)
            print(f"[w{worker_id}] job {job_id} completed in {runtime:.2f}s")
        else:
            if attempts > max_retries:
                move_job_to_dead(job_id, exit_code, output)
                print(f"[w{worker_id}] job {job_id} moved to DLQ (attempts={attempts})")
            else:
                delay = int(backoff_base ** attempts)
                retry_job_schedule(job_id, delay, exit_code, output)
                print(f"[w{worker_id}] job {job_id} scheduled for retry in {delay}s (attempts={attempts})")
        time.sleep(0.1)
def start_workers(count: int = 1):
    procs = []
    print(f"Starting {count} worker(s). PID {os.getpid()}")
    for i in range(count):
        p = mp.Process(target=_worker_loop, args=(i+1,), daemon=False); p.start(); procs.append(p)
    def _signal_handler(signum, frame): print("Received stop signal, shutting down workers gracefully..."); _stop_event.set()
    signal.signal(signal.SIGINT, _signal_handler); signal.signal(signal.SIGTERM, _signal_handler)
    try:
        while any(p.is_alive() for p in procs): time.sleep(0.5)
    except KeyboardInterrupt:
        _stop_event.set()
    for p in procs: p.join(timeout=10)
    print("All workers stopped.")