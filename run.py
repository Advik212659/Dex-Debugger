import sys
import subprocess
import os

REQUIRED = {"flask": "flask", "requests": "requests", "dotenv": "python-dotenv", "gunicorn": "gunicorn"}

def install_deps():
    for mod, pkg in REQUIRED.items():
        try:
            __import__(mod)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])

install_deps()

# Import app at module level so 'gunicorn run:app' can locate it
from app import app

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    print(f"\nCode Debugger is running at http://0.0.0.0:{port}\n")
    app.run(host='0.0.0.0', port=port, debug=True)