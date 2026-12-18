"""Compare the counts and local links on the front page, and the parts of the workcells page,
with the files behind them.

Offline, standard library only. Run from instrument-twins:
    python3 -B -I tools/check_front_page.py
"""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from zlib import decompress

REPO = Path(__file__).resolve().parents[2]
SITE = "https://di-omics.github.io/autonomous-lab-instruments/"
PAGES = ("autolab/index.html", "autolab/arm-lab.html", "README.md", "functional-units/README.md", "index.html", "functional-units/index.html",
         "twins/index.html", "drivers/index.html", "functional-units/workflow/index.html")
LINK = re.compile(r'\]\(([^)\s]+)\)|\b(?:href|src|poster)="([^"]+)"')


def read(path):
    return (REPO / path).read_text(encoding="utf-8")


def counted():
    """Rebuild every sentence of the front page that quotes a count."""
    hall = json.loads(read("data/inventory.json"))["instruments"]
    worlds = json.loads(read("instrument-twins/bench_worlds/results/scorecard.json"))
    release = json.loads(read("instrument-twins/fleet/results/release-check.json"))
    fleet = json.loads(read("instrument-twins/fleet/results/scorecard.json"))
    timing = json.loads(read("instrument-twins/fleet/results/timing.json"))["timing_challenge"]
    channels = json.loads(read("instrument-twins/core_lab/receipt.json"))

    access = Counter(item["access"]["status"] for item in hall)
    route, readback, none = (access.pop(name) for name in
                             ("device_route_listed", "device_readback", "no_native_interface"))
    coverage, software, solved = release["coverage"], worlds["software"], worlds["correct"]
    late = timing["totals"]
    if late["wait_once"]["unnecessary_holds"] != late["recheck_once"]["unnecessary_holds"]:
        raise ValueError("the 2 tied scripts no longer stop early on the same number of cases")
    if fleet["inspect_once_passed"] != fleet["always_accept_after_wait_passed"]:
        raise ValueError("the 2 simpler policies no longer pass the same number of trials")
    return (
        f"{len(hall)} catalog entries in a searchable 3D hall",
        f"{len(hall)} entries across {len({item['category'] for item in hall})} aisles",
        f"{route} entries have a documented device route and {readback} a limited readback. "
        f"{sum(access.values())} are unresolved and {none} have no native interface.",
        f"{worlds['classes']} simulation classes cover all {worlds['instruments_with_a_twin']} entries.",
        f"solved {solved['scripted']:,} of {worlds['trials_per_policy']:,} trials; "
        f"a single pass without retries solved {solved['blind']:,}.",
        f"{release['adapter_ids']} entries have dedicated code: {coverage['device_facing']} "
        f"device-facing and {coverage['data_only']} data readers. "
        f"All {release['adapter_checks']} adapter checks passed offline.",
        f"{software['readback']} of the {coverage['device_facing']} cover a readback",
        f"{software['adapter']} have broader code. The other {coverage['observation_only']} entries",
        f"passed all {fleet['passed']:,} trials across {fleet['passed_instruments']} entries. "
        f"2 simpler policies each passed {fleet['inspect_once_passed']:,}.",
        f"{timing['trials_per_script']:,}-case challenge",
        f"stopped too early on all {late['wait_once']['unnecessary_holds']:,} delayed cases",
        f"shared importer passed {release['shared_import_checks']:,}",
        f"{channels['profiles']} equipment profiles",
        f"expected decision in all {channels['correct']:,} synthetic cases. The average alone "
        f"missed {sum(channels['mean_only_false_accepts'].values()):,} faulty reports.",
    )


class PageLinks(HTMLParser):
    """Collect markup links without reading embedded JavaScript as Markdown."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src", "poster") and value:
                self.links.append(value)


def broken_links(page):
    """Links from a page to this repository, or to its site, that lead nowhere."""
    studies = re.findall(r'"id": "(\w+)"', read("functional-units/layouts.js"))
    if page.endswith(".html"):
        parser = PageLinks()
        parser.feed(read(page))
        parser.close()
        links = parser.links
    else:
        links = map("".join, LINK.findall(read(page)))
    for link in links:
        start, on_site = (REPO / page).parent, page.endswith(".html")
        if link.startswith(SITE):
            start, on_site, link = REPO, True, "./" + link[len(SITE):]
        parts = urlsplit(link)
        if parts.scheme or parts.netloc or not parts.path:
            continue  # another site, or an anchor within the page, which its own script handles
        target = start / unquote(parts.path)
        if on_site and target.is_dir():
            target /= "index.html"
        if not target.exists():
            yield link
        elif parts.fragment and target.suffix == ".html":
            anchor = f'id="{parts.fragment}"'
            if anchor not in target.read_text(encoding="utf-8") and parts.fragment not in studies:
                yield link


def workcells():
    """The workcells page, its data file, its stills and its catalog links have to agree."""
    folder = REPO / "functional-units"
    page, layouts = read("functional-units/index.html"), read("functional-units/layouts.js")
    layouts = json.loads(layouts[layouts.index("{"):layouts.rindex("}") + 1])
    units, stations = (json.loads(text) for text in re.search(
        r"const PRE = \{ units: (\[.*?\]), stations: (\{.*?\}), views: ", page).groups())
    hall = {item["id"] for item in json.loads(read("data/inventory.json"))["instruments"]}
    for key, model in layouts["models"].items():
        if model["catalogId"] not in hall:
            yield f"layouts.js: {key} has no catalog entry {model['catalogId']}"
    if stations.keys() != layouts["models"].keys():
        yield "layouts.js and the workcells page list different instruments"
    names = [[(unit["id"], unit["name"], unit["purpose"]) for unit in side]
             for side in (units, layouts["units"])]
    if names[0] != names[1]:
        yield "layouts.js and the workcells page name different studies"
    data = (folder / "hall.bin").read_bytes()
    if f"hall.bin?v={sha256(data).hexdigest()[:8]}'" not in page:
        yield "functional-units/index.html asks for another version of hall.bin"
    if f"const SIZE = {len(data)};" not in page:
        yield "functional-units/index.html has the wrong size for hall.bin"
    for name in (f"{shape}-{i}.webp" for shape in ("wide", "tall") for i in range(len(units) + 1)):
        if not (folder / "stills" / name).is_file():
            yield f"functional-units/stills/{name} is missing"


def arm_handoffs():
    """Check the release against the recordings embedded in the offline viewer."""
    viewer = read("autolab/arm-lab.html")
    block = re.search(r'<script type="text/plain" id="data">([A-Za-z0-9+/=]+)</script>', viewer)
    if not block:
        yield "Missing arm lab data"
        return
    data = json.loads(decompress(b64decode(block[1], validate=True)))
    if len(data["arms"]) != 11 or len(data["runs"]) != 18 or len(data["troubles"]) != 18:
        yield "Review the published counts for arms, recorded layouts and conditions"
    totals = Counter()
    for key, run in data["runs"].items():
        moves = run["moves"]
        if (len(moves) != 7 or len({tuple(m["pair"]) for m in moves}) != 6 or
                moves[5]["pair"] != ["hotel.slot5", "pherastar.plate"]):
            yield f"Check the recorded route for {key}"
            continue
        for scenario in data["troubles"]:
            result = run["trouble"][scenario][5]
            totals[result["status"]] += 1
            if result["truth"] == "seated" and result["status"] == "held":
                totals["seated_holds"] += 1
    if totals != Counter(verified=108, held=216, seated_holds=90):
        yield f"Check the published handoff figures against {totals}"


def check():
    front = read("README.md")
    claims = counted()
    problems = [f"README.md does not say: {text}" for text in claims if text not in front]
    for page in PAGES:
        problems += [f"{page}: broken link {link}" for link in broken_links(page)]
    problems += workcells()
    problems += arm_handoffs()
    if problems:
        raise SystemExit("\n".join(problems))
    return (f"{len(claims)} statements match their data files, no broken local link on {len(PAGES)} pages, "
            "and the workcell and handoff counts match the recordings")


if __name__ == "__main__":
    print(check())
