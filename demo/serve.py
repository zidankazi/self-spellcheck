# uv run demo/serve.py [port]
# try the demo: builds the font if needed, then serves site/ and prints where.

import errno
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from export import SITE, export


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
try:
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Quiet, directory=SITE))
except OSError as error:
    if error.errno != errno.EADDRINUSE:
        raise
    sys.exit(f"port {port} is taken by something else. try another one:\n\n  uv run demo/serve.py {port + 1}\n")

export()
print(f"\n  http://localhost:{port}/\n\nctrl-c to stop", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
