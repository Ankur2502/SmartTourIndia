# Deployment preparation

Use one Uvicorn worker in production so admission control applies to all itinerary requests. In PowerShell:

```powershell
$env:SMARTTOUR_PRODUCTION = '1'
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1
```

Check `/`, `/app/`, `/api/v1/health` and itinerary generation. Remove the variable with `Remove-Item Env:SMARTTOUR_PRODUCTION` before running the normal regression suite. Existing error handlers log unexpected exceptions without exposing tracebacks to clients. Admission control is not a security boundary, rate limiter, request-size cap or hard solver deadline. Docker, dependency locking, resource tuning and hosting verification remain pending.
