# QueueCTL — background job queue (CLI + dashboard)

## Quick start (Windows, PowerShell)
# 1. create venv using Python 3.14 (recommended) or 3.11
py -3.14 -m venv .venv
. .\.venv\Scripts\Activate.ps1

# 2. install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. initialize DB
python -c "import db; db.init_db(); print('DB initialized')"

# 4. enqueue & run worker
python queuectl.py enqueue "echo Hello from QueueCTL" --priority 2 --timeout 5
python queuectl.py worker start 1

# 5. open dashboard
python -m uvicorn dashboard:app --host 0.0.0.0 --port 8000 --reload
# open http://localhost:8000

🎥 **Demo video:** https://aseblr-my.sharepoint.com/:v:/g/personal/bl_en_u4cse22025_bl_students_amrita_edu/EeZ3Qlab_LBOkfwxL9k_cjYBnOJOhq6b0PeWnxkm-kG11g?e=3NgF0L&nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJTdHJlYW1XZWJBcHAiLCJyZWZlcnJhbFZpZXciOiJTaGFyZURpYWxvZy1MaW5rIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXcifX0%3D
