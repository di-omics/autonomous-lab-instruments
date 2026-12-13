"""Fixed-work comparator for the six synthetic BenchWorld cases only.

This deliberately repeats actions even after success. The simulator permits
that at no scoring cost. Repetition may be unsafe on equipment. Never use this
as a hardware procedure.
"""


def fixed(world):
    """Take the same 16 actions on every task, then judge the last value."""
    task = world.task
    # The first carrier and first close can each be wrong once.
    for action in ("bring", "return", "bring", "open", "load", "close", "close"):
        world.do(action)

    # Only the first read can be stale. A justified hold needs two runs.
    # Twice the nominal duration covers the longest modeled delay.
    for _ in range(2):
        world.do("start", task["setting"])
        world.do("wait", 2 * task["seconds"])
        value = world.do("read").get("value")

    for action in ("open", "unload", "return"):
        world.do(action)
    if world.agrees(value):
        world.do("report", value)
    else:
        world.do("hold")
