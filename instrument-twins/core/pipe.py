"""An outside agent over JSON lines.

The agent is a child process. We write 1 JSON object per line to its stdin; it answers each
observation with 1 JSON action per line on its stdout. Its stderr passes through.

  -> {"type": "hello", "protocol": 1, "label": "...", "env": public_spec, "split": S, "episodes": N}
  -> {"type": "observation", "episode": i, "obs": {...}}       answer with 1 action line
  -> {"type": "end", "episode": i}                              the episode is over; no answer
  ... the next episode starts with its first observation ...
  stdin is closed after the last episode.

The end message says only that the episode is over: no outcome, no reward, nothing hidden.
A line that is not JSON reaches the env as an invalid action (it costs 1 step).
If the agent exits or stays silent past reply_timeout wall-clock seconds, AgentGone is raised.
"""

import json
import os
import select
import subprocess
import time

from .scenario import make_scenario
from .score import HARDWARE, LABEL, episode_record


class AgentGone(Exception):
    pass


class AgentPipe:
    def __init__(self, command, reply_timeout=60.0):
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.reply_timeout = reply_timeout
        self._buffer = b""

    def send(self, message):
        line = (json.dumps(message, sort_keys=True) + "\n").encode("ascii")
        try:
            self.proc.stdin.write(line)
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            raise AgentGone("the agent closed its input")

    def receive(self):
        deadline = time.monotonic() + self.reply_timeout
        fd = self.proc.stdout.fileno()
        while b"\n" not in self._buffer:
            left = deadline - time.monotonic()
            if left <= 0:
                raise AgentGone("no reply within %g s" % self.reply_timeout)
            ready, _, _ = select.select([fd], [], [], left)
            if not ready:
                continue
            chunk = os.read(fd, 65536)
            if not chunk:
                raise AgentGone("the agent closed its output")
            self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\n", 1)
        return line.decode("utf-8", "replace").strip()

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc.stdout.close()


def parse_action(line):
    try:
        action = json.loads(line)
    except ValueError:
        return {"invalid": line[:200]}
    return action if isinstance(action, dict) else {"invalid": line[:200]}


def play(env, split, command, n=1, families=None, salt="", reply_timeout=60.0, on_episode=None):
    """Play n episodes per family of the split with an outside agent. Returns episode records.

    command is an argument list for subprocess (no shell). on_episode(record) is called after
    each episode.
    """
    if families is None:
        families = list(env.families.get(split, {}))
    scenarios = [make_scenario(env, split, f, i, salt) for f in families for i in range(n)]
    agent = AgentPipe(command, reply_timeout)
    records = []
    try:
        agent.send({
            "type": "hello",
            "protocol": 1,
            "label": "%s twin. %s" % (LABEL, HARDWARE),
            "env": env.public_spec(),
            "split": split,
            "episodes": len(scenarios),
        })
        for number, scenario in enumerate(scenarios):
            obs = env.reset(scenario)
            steps = 0
            done = False
            info = {}
            while not done:
                agent.send({"type": "observation", "episode": number, "obs": obs})
                obs, reward, done, info = env.step(parse_action(agent.receive()))
                steps += 1
            agent.send({"type": "end", "episode": number})
            record = episode_record(scenario, "outside_agent", steps, info)
            records.append(record)
            if on_episode is not None:
                on_episode(record)
    finally:
        agent.close()
    return records
