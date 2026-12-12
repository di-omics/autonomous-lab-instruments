"""Transports: how a Backend talks to an instrument or to a twin.

Transport contract (bytes):
  write(data: bytes)
  read_until(terminator: bytes, timeout: float) -> bytes   the reply including the terminator
  read(n: int, timeout: float) -> bytes                    exactly n bytes (fixed-length frames)
  reset_input()                                            drop bytes that have already arrived
Both read methods raise TransportTimeout if the bytes are not there in time.

LoopbackTransport(twin, clock)   a WireTwin on a virtual line. No wall clock.
SocketTransport(host, port)      the same contract over TCP, in wall-clock time.
MethodLoopback(twin, clock)      for a MethodTwin: call(name, **args) -> value.

Time on a loopback line: each reply is due at (time of write + its delay). Reading moves the
clock and the twin forward to the next due reply. If no complete reply is due before the
timeout, the clock moves by exactly the timeout and TransportTimeout is raised. The late reply
stays queued and arrives at its due time, as on a real line. reset_input() drops only bytes
that have already arrived.
"""

import socket
import time

from .errors import TransportTimeout

_EPS = 1e-9


class Transport:
    """The interface every Backend is written against."""

    def write(self, data):
        raise NotImplementedError

    def read_until(self, terminator, timeout):
        raise NotImplementedError

    def read(self, n, timeout):
        raise NotImplementedError

    def reset_input(self):
        raise NotImplementedError


class LoopbackTransport(Transport):
    """A WireTwin behind a virtual line. All time is virtual."""

    def __init__(self, twin, clock):
        self.twin = twin
        self.clock = clock
        self._pending = []  # sorted list of (due_time, sequence, bytes)
        self._seq = 0
        self._buffer = bytearray()

    def elapse(self, seconds):
        """Move the clock and the twin forward together, then deliver due replies."""
        if seconds < 0:
            raise ValueError("time cannot move backwards: %r" % (seconds,))
        if seconds > 0:
            self.clock.advance(seconds)
            self.twin.advance(seconds)
        self._deliver()

    def _deliver(self):
        now = self.clock.now()
        while self._pending and self._pending[0][0] <= now + _EPS:
            self._buffer.extend(self._pending.pop(0)[2])

    def write(self, data):
        now = self.clock.now()
        for delay, reply in self.twin.feed(bytes(data)):
            if delay < 0:
                raise ValueError("a twin reply delay cannot be negative: %r" % (delay,))
            self._pending.append((now + float(delay), self._seq, bytes(reply)))
            self._seq += 1
        self._pending.sort()
        self._deliver()

    def _wait_for(self, enough, timeout, what):
        deadline = self.clock.now() + float(timeout)
        while True:
            self._deliver()
            n = enough()
            if n >= 0:
                out = bytes(self._buffer[:n])
                del self._buffer[:n]
                return out
            now = self.clock.now()
            if self._pending and self._pending[0][0] <= deadline + _EPS:
                self.elapse(max(0.0, self._pending[0][0] - now))
            else:
                self.elapse(max(0.0, deadline - now))
                raise TransportTimeout("no %s within %g s" % (what, timeout))

    def read_until(self, terminator, timeout):
        def enough():
            i = self._buffer.find(terminator)
            return -1 if i < 0 else i + len(terminator)

        return self._wait_for(enough, timeout, "reply ending in %r" % (terminator,))

    def read(self, n, timeout):
        def enough():
            return n if len(self._buffer) >= n else -1

        return self._wait_for(enough, timeout, "%d-byte reply" % n)

    def reset_input(self):
        self._deliver()
        del self._buffer[:]


class MethodLoopback:
    """A MethodTwin behind method calls. call() moves virtual time by the twin's delay."""

    def __init__(self, twin, clock):
        self.twin = twin
        self.clock = clock

    def elapse(self, seconds):
        if seconds < 0:
            raise ValueError("time cannot move backwards: %r" % (seconds,))
        if seconds > 0:
            self.clock.advance(seconds)
            self.twin.advance(seconds)

    def call(self, name, /, **args):
        delay, value = self.twin.call(name, **args)
        self.elapse(float(delay))
        return value


class SocketTransport(Transport):
    """The Transport contract over TCP, in wall-clock time."""

    def __init__(self, host, port, connect_timeout=5.0):
        self.sock = socket.create_connection((host, port), timeout=connect_timeout)
        self._buffer = bytearray()

    def write(self, data):
        self.sock.sendall(bytes(data))

    def _wait_for(self, enough, timeout, what):
        deadline = time.monotonic() + float(timeout)
        while True:
            n = enough()
            if n >= 0:
                out = bytes(self._buffer[:n])
                del self._buffer[:n]
                return out
            left = deadline - time.monotonic()
            if left <= 0:
                raise TransportTimeout("no %s within %g s" % (what, timeout))
            self.sock.settimeout(left)
            try:
                chunk = self.sock.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                raise TransportTimeout("connection closed while waiting for %s" % what)
            self._buffer.extend(chunk)

    def read_until(self, terminator, timeout):
        def enough():
            i = self._buffer.find(terminator)
            return -1 if i < 0 else i + len(terminator)

        return self._wait_for(enough, timeout, "reply ending in %r" % (terminator,))

    def read(self, n, timeout):
        def enough():
            return n if len(self._buffer) >= n else -1

        return self._wait_for(enough, timeout, "%d-byte reply" % n)

    def reset_input(self):
        self.sock.settimeout(0.0)
        try:
            while True:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
        except (BlockingIOError, socket.timeout):
            pass
        del self._buffer[:]

    def close(self):
        self.sock.close()
