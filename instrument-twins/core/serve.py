"""A WireTwin on a TCP port of 127.0.0.1, so a real driver can connect to the twin unchanged.

Time here is wall-clock time multiplied by speed: at speed 10 a reply with a 5 s delay arrives
after 0.5 s, and the twin advances 10 s for every wall-clock second. 1 client at a time; the
twin keeps its state between clients. Only 127.0.0.1 is served.
"""

import select
import socket
import threading
import time

HOST = "127.0.0.1"


class TwinServer:
    def __init__(self, twin, port=0, speed=1.0):
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.twin = twin
        self.speed = float(speed)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((HOST, port))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self._stop = threading.Event()
        self._thread = None
        self._last = time.monotonic()

    def _tick(self):
        """Advance the twin by the wall-clock time since the last tick, times speed."""
        now = time.monotonic()
        if now > self._last:
            self.twin.advance((now - self._last) * self.speed)
        self._last = now
        return now

    def serve_forever(self):
        self.sock.settimeout(0.2)
        while not self._stop.is_set():
            self._tick()
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                self._serve_client(conn)
            finally:
                conn.close()

    def _serve_client(self, conn):
        conn.settimeout(5.0)  # recv only runs after select says readable
        queue = []  # sorted (due_wall_time, sequence, bytes)
        seq = 0
        while not self._stop.is_set():
            now = self._tick()
            while queue and queue[0][0] <= now:
                try:
                    conn.sendall(queue.pop(0)[2])
                except OSError:
                    return
            wait = 0.2 if not queue else max(0.0, min(0.2, queue[0][0] - now))
            readable, _, _ = select.select([conn], [], [], wait)
            if not readable:
                continue
            try:
                data = conn.recv(4096)
            except (ConnectionResetError, socket.timeout):
                data = b""
            if not data:
                return
            now = self._tick()
            for delay, reply in self.twin.feed(data):
                queue.append((now + float(delay) / self.speed, seq, bytes(reply)))
                seq += 1
            queue.sort()

    def start(self):
        """Serve in a background thread (used by tests)."""
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self.sock.close()


def serve_twin(twin, port, speed=1.0, out=print):
    """Serve until Ctrl-C. The twin must already be reset."""
    server = TwinServer(twin, port, speed)
    out("serving twin on %s:%d at speed %g; Ctrl-C stops" % (HOST, server.port, speed))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
