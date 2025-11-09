# dashboard.py - minimal FastAPI dashboard for QueueCTL (robust import handling)
import sys

# Attempt imports and show friendly errors for optional dependencies
try:
    from fastapi import FastAPI, Request, Form
    from fastapi.responses import HTMLResponse, RedirectResponse
    from fastapi.templating import Jinja2Templates
    import uvicorn
except Exception as e:
    print("Failed to import FastAPI or dependencies for the dashboard.")
    print("Reason:", str(e))
    print()
    print("Common fixes:")
    print("  1) Create a venv with Python 3.11 or 3.12 and install requirements.")
    print("  2) Install missing optional packages: pip install python-multipart aiofiles")
    print()
    print("If you want to run the CLI/worker only, you can ignore this error.")
    sys.exit(1)

# Now the rest of dashboard code (unchanged)
from db import list_jobs, get_job, update_job_fields, get_metrics, init_db, enqueue_job
from models import Job
import os

app = FastAPI()
templates = Jinja2Templates(directory="templates")
os.makedirs('templates', exist_ok=True)

@app.on_event('startup')
def startup():
    init_db()

@app.get('/', response_class=HTMLResponse)
def index(request: Request):
    jobs = list_jobs()
    metrics = get_metrics()
    return templates.TemplateResponse('index.html', { 'request': request, 'jobs': jobs, 'metrics': metrics })

@app.get('/dlq', response_class=HTMLResponse)
def dlq(request: Request):
    rows = list_jobs('dead')
    return templates.TemplateResponse('dlq.html', { 'request': request, 'jobs': rows })

@app.post('/dlq/retry')
def dlq_retry(job_id: str = Form(...)):
    j = get_job(job_id)
    if j and j['state']=='dead':
        update_job_fields(job_id, state='pending', attempts=0, run_at="1970-01-01T00:00:00Z")
    return RedirectResponse(url='/', status_code=303)

@app.post('/enqueue')
def web_enqueue(command: str = Form(...), priority: int = Form(0), timeout: int = Form(None)):
    job = Job.new(command=command, max_retries=int(3), timeout=(int(timeout) if timeout else None), priority=int(priority))
    enqueue_job(job)
    return RedirectResponse(url='/', status_code=303)

if __name__ == '__main__':
    # prefer uvicorn runner for reloading
    uvicorn.run('dashboard:app', host='0.0.0.0', port=8000, reload=True)
