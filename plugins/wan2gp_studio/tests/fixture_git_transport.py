"""Loopback transport for disposable Git fixtures on Windows without a working sh.exe."""
import socketserver
import subprocess
import threading
from contextlib import contextmanager


@contextmanager
def serve_fixtures(root):
    # Only the three sample repositories and an intentionally absent path are addressable.
    allowed = {"/" + name: root / name for name in ("Current-Plugin", "Fork-Plugin", "Behind-Plugin")}
    allowed["/nowhere"] = root.parent / "nowhere"

    class Handler(socketserver.StreamRequestHandler):
        timeout = 20

        def handle(self):
            header = self.rfile.read(4)
            if not header:
                return
            size = int(header, 16)
            if not 4 < size < 4096:
                return
            request = self.rfile.read(size - 4).split(b"\0", 1)[0].decode("ascii")
            command, _, name = request.partition(" ")
            if command != "git-upload-pack" or name not in allowed:
                return
            # Let Git itself advertise refs, negotiate pack contents and report missing repos.
            with subprocess.Popen(["git", "upload-pack", str(allowed[name])],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, bufsize=0) as git:
                def inbound():
                    try:
                        while chunk := self.rfile.read1(65536):
                            git.stdin.write(chunk)
                    except (OSError, ValueError):
                        pass

                pump = threading.Thread(target=inbound, daemon=True)
                pump.start()
                try:
                    while chunk := git.stdout.read(65536):
                        self.wfile.write(chunk)
                    if git.wait(timeout=5):
                        error = b"ERR " + git.stderr.read(2048)
                        self.wfile.write(f"{len(error)+4:04x}".encode() + error)
                finally:
                    if git.poll() is None:
                        git.terminate()
                    self.connection.shutdown(0)
                    pump.join(2)

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield "git://127.0.0.1:" + str(server.server_address[1])
        finally:
            server.shutdown()
            worker.join()
