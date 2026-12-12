"""Virtual time. Nothing in loopback mode reads the wall clock."""


class VirtualClock:
    """Seconds since the start of the episode. Moves only when advance() is called."""

    def __init__(self, start=0.0):
        self._now = float(start)

    def now(self):
        return self._now

    def advance(self, seconds):
        if seconds < 0:
            raise ValueError("time cannot move backwards: %r" % (seconds,))
        self._now += float(seconds)
