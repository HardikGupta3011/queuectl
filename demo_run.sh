#!/usr/bin/env bash
set -e
export QUEUECTL_DB=data/queue.db
python -c "import db; db.init_db(); print('DB initialized')"
python queuectl.py enqueue "echo Hello World" --priority 5 --timeout 5
python -c "import worker; worker.start_workers(1)" &
WPID=$!
sleep 3
kill -INT $WPID || true
python queuectl.py status
python queuectl.py list --state completed
python queuectl.py list --state dead
