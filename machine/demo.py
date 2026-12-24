# uv run machine/demo.py
# builds the font if it isn't there, serves the repository on a free port and
# opens the demo page.

import subprocess
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if not (ROOT / "build/SpellingMachine-Regular.woff2").exists():
    subprocess.run([sys.executable, str(ROOT / "machine/make.py")], check=True)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT))
url = f"http://127.0.0.1:{server.server_port}/demo/machine.html"
print(f"{url}  (ctrl-c to stop)")
webbrowser.open(url)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
