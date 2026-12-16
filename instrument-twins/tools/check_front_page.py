"""Compare the counts and local links on the front page with the files behind them.

Offline, standard library only. Run from instrument-twins:
    python3 -B -I tools/check_front_page.py
"""
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parents[2]
SITE = "https://di-omics.github.io/autonomous-lab-instruments/"
PAGES = ("README.md", "functional-units/README.md", "index.html", "functional-units/index.html",
         "twins/index.html", "drivers/index.html")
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


def broken_links(page):
    """Links from a page to this repository, or to its site, that lead nowhere."""
    studies = re.findall(r'"id": "(\w+)"', read("functional-units/layouts.js"))
    for link in map("".join, LINK.findall(read(page))):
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


def check():
    front = read("README.md")
    claims = counted()
    problems = [f"README.md does not say: {text}" for text in claims if text not in front]
    for page in PAGES:
        problems += [f"{page}: broken link {link}" for link in broken_links(page)]
    if problems:
        raise SystemExit("\n".join(problems))
    return f"{len(claims)} statements match their data files, and no broken local link on {len(PAGES)} pages"


if __name__ == "__main__":
    print(check())
