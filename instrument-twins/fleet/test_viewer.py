"""Checks for the offline fleet report and its local instrument search."""

import csv
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fleet.viewer import RESULT_FIELDS, public_link, write_viewer


class ViewerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.results = self.base / "results.tsv"
        self.catalog = self.base / "catalog.json"
        self.html = self.base / "index.html"
        entries = {}
        with self.results.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=RESULT_FIELDS, delimiter="\t")
            writer.writeheader()
            for i in range(15):
                key = f"fixture-{i:02d}"
                domain = "logistics" if i == 13 else "optics"
                status = "device_readback" if i == 14 else "interface_unverified"
                writer.writerow(dict(id=key, manufacturer="Example", model=f"Fixture {i:02d}", inventory="public_hall",
                                     domain=domain, model_family="marker", model_scope="synthetic",
                                     modeled_operation="Reference check", model_assumptions="</script><b>phantom</b>",
                                     evidence_source="https://example.org/reference", interface_status=status, seeded_episodes=12,
                                     passed=12, false_accepts=0, unnecessary_holds=0, status="pass"))
                entries[key] = dict(interface_status=status, device_type="sensor", local_adapter="example_adapter",
                                    exact_external_contract_unresolved=True, scope="reference only", gaps=["No validation run"],
                                    plan=dict(track="Readback", prerequisite="Capture ID", first_adapter="Parse readback",
                                              reference_artifact="marker log", bench_acceptance="Match marker log"),
                                    routes=[dict(name="SignalTrace" if i == 13 else "Driver", url="javascript:alert(1)",
                                                 scope="Metadata", role="row_evidence", access="Unverified",
                                                 license="Unknown", origin="test")])
        self.catalog.write_text(json.dumps({"instruments": entries}))

    def test_offline_generation_and_id_consistency(self):
        write_viewer(self.results, self.catalog, self.html)
        page = self.html.read_text()
        self.assertNotIn("javascript:alert(1)", page)
        self.assertNotIn("</script><b>phantom</b>", page)
        self.assertIn(r"\u003c/script>", page)
        data = json.loads(self.catalog.read_text())
        del data["instruments"]["fixture-00"]
        self.catalog.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            write_viewer(self.results, self.catalog, self.html)

    def test_source_links(self):
        self.assertEqual(public_link("https://example.com/paper"), "https://example.com/paper")
        for url in ("file:///tmp", "javascript:alert(1)", "data:text/html,1", "//example.com",
                    "https://user:password@example.com", "https://host\\@example.com", "http://[", "\t"):
            self.assertEqual(public_link(url), "")

    def test_archived_and_withdrawn_sources(self):
        from fleet.viewer import SOURCE_LINKS, load_records
        old = next(k for k, v in SOURCE_LINKS.items() if v.endswith("#page=59"))
        withdrawn = next(k for k, v in SOURCE_LINKS.items() if not v)
        self.assertEqual(public_link(old), SOURCE_LINKS[old])
        self.assertEqual(public_link(withdrawn), "")
        data = json.loads(self.catalog.read_text())
        data["instruments"]["fixture-00"]["routes"][0]["url"] = withdrawn
        self.catalog.write_text(json.dumps(data))
        route = load_records(self.results, self.catalog)[0]["routes"][0]
        self.assertEqual(route["url"], "")
        self.assertIn("no longer public", route["access"])

    def test_search_filters_and_details_in_chrome(self):
        # Prefer the installed Chrome binary over Ubuntu's Chromium launcher.
        # Allow for cold start on shared CI runners. Always require the DOM proof below.
        chrome = (shutil.which("google-chrome") or shutil.which("chromium")
                  or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if not Path(chrome).is_file():
            self.skipTest("Headless Chrome is unavailable")
        write_viewer(self.results, self.catalog, self.html)
        # Exercise the generated UI in an isolated profile. The probe stays in this temporary test file.
        probe = """<script>
        try {
          const expect=(v,m)=>{if(!v)throw Error(m);};
          const change=(id,value,type='change')=>{
            const control=document.getElementById(id);control.value=value;control.dispatchEvent(new Event(type));};
          const text=id=>document.getElementById(id).textContent;
          expect(text('overview').includes('180 synthetic episodes'),'total');
          expect(text('detail').includes('fixture-13'),'permalink '+location.href+' '+text('detail').slice(0,55));
          document.getElementById('prev').click();
          expect(text('detail').includes('fixture-00'),'previous page');
          document.getElementById('next').click();
          expect(text('detail').includes('fixture-12'),'next page');
          document.querySelectorAll('.record')[1].click();
          expect(document.querySelector('[aria-current="true"]').textContent.includes('13'),'selected row');
          change('query','signaltrace','input');
          expect(text('count')==='1 of 15 instruments'&&text('detail').includes('python3 run.py fleet demo fixture-13'),'driver search');
          expect(!document.querySelector('#detail b'),'markup treated as text');
          expect(!Array.from(document.links).some(a=>a.protocol==='javascript:'),'safe links');
          change('interface_status','device_readback');
          expect(text('detail').includes('No matching instruments'),'combined filters');
          change('query','','input');
          expect(text('detail').includes('fixture-14'),'status filter');
          change('interface_status','');change('domain','logistics');change('status','pass');
          expect(text('count')==='1 of 15 instruments'&&text('detail').includes('fixture-13'),'domain filter');
          document.body.dataset.testStatus='ok';
        } catch(error){document.body.dataset.testStatus=String(error);}
        </script>"""
        page = self.html.read_text().replace("</body>", probe + "</body>")
        self.html.write_text(page)
        result = subprocess.run([chrome, "--headless", "--disable-gpu", "--disable-extensions",
                                 "--no-first-run", "--disable-background-networking",
                                 "--user-data-dir=" + str(self.base / "profile"),
                                 "--dump-dom", self.html.as_uri() + "#fixture-13"],
                                capture_output=True, timeout=60, text=True, check=True)
        body = next((line for line in result.stdout.splitlines() if "<body" in line), "")
        self.assertIn('<body data-test-status="ok">', body[:500])


if __name__ == "__main__":
    unittest.main()
