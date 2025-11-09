#!/usr/bin/env python3
# queuectl.py - argparse-based CLI replacement for QueueCTL (avoids Typer/Click issues)

import argparse
import json
from datetime import datetime
from rich.console import Console
from rich.table import Table
from models import Job
from db import init_db, enqueue_job, list_jobs, get_job, update_job_fields, get_metrics
from worker import start_workers
from config import get_config, set_config

console = Console()

# ───────────────────────────────────────────────────────────────────────────────
# Command: enqueue
# ───────────────────────────────────────────────────────────────────────────────
def cmd_enqueue(args):
    init_db()
    raw = args.raw
    job_id = args.id
    max_retries = args.max_retries
    timeout = args.timeout
    priority = args.priority
    try:
        parsed = json.loads(raw)
        cmd = parsed.get("command") or ""
        jid = parsed.get("id") or job_id
        mr = parsed.get("max_retries") or max_retries or int(get_config("max_retries", "3"))
        to = parsed.get("timeout") or timeout
        pr = parsed.get("priority") or priority
    except Exception:
        cmd = raw
        jid = job_id
        mr = max_retries or int(get_config("max_retries", "3"))
        to = timeout
        pr = priority

    job = Job.new(command=cmd, job_id=jid, max_retries=mr, timeout=to, priority=pr)
    enqueue_job(job)
    console.print(f"[green]Enqueued job[/green] id={job.id} command={job.command} "
                  f"timeout={job.timeout} priority={job.priority}")

# ───────────────────────────────────────────────────────────────────────────────
# Command: worker start/stop
# ───────────────────────────────────────────────────────────────────────────────
def cmd_worker(args):
    init_db()
    if args.action == "start":
        count = args.count if args.count is not None else 1
        start_workers(count=count)
    elif args.action == "stop":
        console.print("[yellow]If you launched workers via `queuectl worker start`, press Ctrl-C to stop them.[/yellow]")

# ───────────────────────────────────────────────────────────────────────────────
# Command: status
# ───────────────────────────────────────────────────────────────────────────────
def cmd_status(args):
    init_db()
    rows = list_jobs()
    counts = {}
    for r in rows:
        counts[r['state']] = counts.get(r['state'], 0) + 1
    table = Table(title="Queue Status")
    table.add_column("State")
    table.add_column("Count")
    for st, ct in counts.items():
        table.add_row(st, str(ct))
    console.print(table)
    console.print(f"Config: max_retries={get_config('max_retries')}, backoff_base={get_config('backoff_base')}")
    console.print("\n[bold]Metrics:[/bold]")
    for k, v in get_metrics().items():
        console.print(f"  {k} = {v}")

# ───────────────────────────────────────────────────────────────────────────────
# Command: list
# ───────────────────────────────────────────────────────────────────────────────
def cmd_list(args):
    init_db()
    rows = list_jobs(args.state)
    table = Table(title=f"Jobs ({args.state or 'all'})")
    table.add_column("id", style="cyan")
    table.add_column("state")
    table.add_column("attempts")
    table.add_column("max_retries")
    table.add_column("run_at")
    table.add_column("priority")
    table.add_column("timeout")
    table.add_column("command")
    for r in rows:
        table.add_row(
            r['id'], r['state'], str(r['attempts']), str(r['max_retries']),
            r['run_at'], str(r.get('priority') or 0), str(r.get('timeout') or ''),
            r['command']
        )
    console.print(table)

# ───────────────────────────────────────────────────────────────────────────────
# Command: DLQ
# ───────────────────────────────────────────────────────────────────────────────
def cmd_dlq(args):
    init_db()
    if args.action == "list":
        rows = list_jobs("dead")
        table = Table(title="Dead Letter Queue (DLQ)")
        table.add_column("id", style="cyan")
        table.add_column("command")
        table.add_column("attempts")
        table.add_column("last_exit_code")
        for r in rows:
            table.add_row(r['id'], r['command'], str(r['attempts']), str(r['last_exit_code']))
        console.print(table)

    elif args.action == "retry":
        if not args.job_id:
            console.print("[red]Please provide --job-id to retry[/red]")
            return
        j = get_job(args.job_id)
        if not j:
            console.print("[red]No such job found[/red]")
            return
        if j['state'] != 'dead':
            console.print(f"[yellow]Job {args.job_id} is not in DLQ (current state: {j['state']})[/yellow]")
            return
        update_job_fields(
            args.job_id,
            state='pending',
            attempts=0,
            run_at=datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        console.print(f"[green]Job {args.job_id} retried from DLQ[/green]")

# ───────────────────────────────────────────────────────────────────────────────
# Command: config
# ───────────────────────────────────────────────────────────────────────────────
def cmd_config(args):
    init_db()
    if args.action == "get":
        v = get_config(args.key)
        console.print(f"{args.key} = {v}")
    elif args.action == "set":
        if args.value is None:
            console.print("[red]Please provide a value to set[/red]")
