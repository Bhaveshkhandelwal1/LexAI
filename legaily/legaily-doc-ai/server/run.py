import sys
from pathlib import Path

# Ensure server root is on path (project_paths, ingest scripts, etc.)
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apps.main import app

if __name__ == "__main__":
    import os
    import uvicorn
    from apps.config.settings import get_settings

    s = get_settings()
    workers = int(os.environ.get("WORKERS", "1"))
    use_reload = workers == 1
    
    uvicorn.run("apps.main:app", host=s.host, port=s.port, reload=use_reload, workers=workers)