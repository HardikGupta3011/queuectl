    Windows service note:

You can run QueueCTL workers as a Windows service using NSSM (Non-Sucking Service Manager).
Example steps:
1. Download nssm.exe and place it in PATH.
2. Install service:
   nssm install QueueCTLWorker "C:\path\to\.venv\Scripts\python.exe" "C:\path\to\queuectl.py" "worker" "start" "1"
3. Configure service to start automatically and set working directory.
4. Start service: nssm start QueueCTLWorker
