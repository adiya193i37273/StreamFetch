import os
import sys
from pathlib import Path


def start_server(app_files_dir: str) -> None:
    """Entry point called by Android MainActivity to run StreamFetch."""
    os.environ["STREAMFETCH_DATA_DIR"] = app_files_dir
    os.chdir(app_files_dir)
    Path(app_files_dir, "downloads").mkdir(parents=True, exist_ok=True)
    import app
    app.app.run(host="127.0.0.1", port=5050, debug=False, threaded=True, use_reloader=False)
