"""Compare the browser twin with the Python twin, reply by reply, for every entry and case.

Uses node if it is installed, or the JavaScript engine that ships with macOS.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench_worlds import CASES, CLASSES, TWINS, play

ENGINE = ROOT.parent / "twins/engine.js"
SHOWCASE = ENGINE.with_name("showcase.js")
RUNNER = """
var out = [], ids = Object.keys(TWINS), i, j, w;
for (i = 0; i < ids.length; i++) for (j = 0; j < CASES.length; j++) {
  w = BenchTwin.scripted(new BenchTwin.World(ids[i], CLASSES[TWINS[ids[i]]], SEED, CASES[j]));
  out.push([ids[i], CASES[j], w.task, w.log, w.outcome]);
}
var gallery = BENCH_EXAMPLES.map(function (item, index) {
  var key = item[0], problem = item[1], exampleSeed = index % 4;
  var session = BenchTwin.scripted(new BenchTwin.World(key, CLASSES[TWINS[key]], exampleSeed, problem));
  return [key, problem, exampleSeed, session.log, session.outcome];
});
var text = JSON.stringify([out, gallery]);
"""


def available():
    return shutil.which("node") or shutil.which("osascript")


def compare(seed=0):
    node = shutil.which("node")
    data = "".join(f"var {name} = {json.dumps(value)};\n" for name, value in
                   (("TWINS", TWINS), ("CLASSES", CLASSES), ("CASES", CASES), ("SEED", seed)))
    with TemporaryDirectory() as folder:
        script = Path(folder) / "check.js"
        script.write_text(ENGINE.read_text(encoding="utf-8") + SHOWCASE.read_text(encoding="utf-8") + data + RUNNER + ("console.log(text);" if node else "text;"),
                          encoding="utf-8")
        command = [node, str(script)] if node else ["osascript", "-l", "JavaScript", str(script)]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
    episodes, gallery = json.loads(result.stdout)
    # The gallery reuses the scored simulations. Do not double count these traces.
    if (len({row[0] for row in gallery}) != len(CASES)
            or sorted(row[1] for row in gallery) != sorted(CASES)):
        raise ValueError("the gallery must exercise each case on a different entry")
    for key, case, example_seed, log, outcome in gallery:
        example = play(key, example_seed, case)
        if not outcome["correct"] or [log, outcome] != [example.log, example.outcome]:
            raise ValueError(f"gallery and Python disagree on {key}, {case}")
    if len(episodes) != len(TWINS) * len(CASES):
        raise ValueError("the browser twin skipped episodes")
    replies = 0
    for key, case, task, log, outcome in episodes:
        world = play(key, seed, case)
        if [task, log, outcome] != [world.task, world.log, world.outcome]:
            raise ValueError(f"browser and Python twins disagree on {key}, {case}")
        replies += len(log)
    return len(episodes), replies


if __name__ == "__main__":
    if not available():
        raise SystemExit("install node to run this check")
    print("%d episodes and %d replies match" % compare())
