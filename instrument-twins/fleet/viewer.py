"""Render the fleet results and interface catalog as a single offline HTML file."""

import argparse
import csv
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


RESULT_FIELDS = (
    "id", "manufacturer", "model", "inventory", "domain", "model_family", "model_scope",
    "modeled_operation", "model_assumptions", "evidence_source", "interface_status",
    "seeded_episodes", "passed", "false_accepts", "unnecessary_holds", "status",
)
COUNTS = ("seeded_episodes", "passed", "false_accepts", "unnecessary_holds")


# Retain the original evidence addresses in the pinned catalog and restore
# working links when rendering the viewer. An empty value means withdrawn.
SOURCE_LINKS = json.loads(Path(__file__).with_name("source_links.json").read_text(encoding="utf-8"))


def public_link(value):
    """Return only explicit HTTP(S) links, without embedded credentials."""
    if isinstance(value, str):
        value = SOURCE_LINKS.get(value, value)
    if not isinstance(value, str) or any(ord(char) < 32 or char in "\\ " for char in value):
        return ""
    try:
        parsed = urlsplit(value)
        if parsed.scheme in {"http", "https"} and parsed.hostname and parsed.username is None:
            return value
    except ValueError:
        pass
    return ""


def load_records(results, catalog):
    interfaces = json.loads(catalog.read_text(encoding="utf-8"))["instruments"]
    records = {}
    with results.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, delimiter="\t")
        missing = set(RESULT_FIELDS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError("Results missing fields: " + ", ".join(sorted(missing)))
        for row in reader:
            key = row["id"]
            if key in records or key not in interfaces or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", key):
                raise ValueError("Duplicate, unknown or invalid instrument ID: " + key)
            item = {field: row[field] for field in RESULT_FIELDS}
            entry = interfaces[key]
            if entry["interface_status"] != item["interface_status"]:
                raise ValueError("Interface status differs between inputs: " + key)
            for field in COUNTS:
                item[field] = int(item[field])
                if item[field] < 0 or item[field] > item["seeded_episodes"]:
                    raise ValueError("Out-of-range episode count: " + key)
            item.update({field: entry[field] for field in (
                "device_type", "scope", "exact_external_contract_unresolved", "local_adapter", "gaps", "plan",
            )})
            item["routes"] = []
            for original in entry["routes"]:
                route = dict(original, url=public_link(original["url"]))
                if original["url"] in SOURCE_LINKS and not route["url"]:
                    route["access"] = "The cited repository is no longer public."
                item["routes"].append(route)
            if "starting_url" in item["plan"]:
                item["plan"]["starting_url"] = public_link(item["plan"]["starting_url"])
            item["evidence_source"] = public_link(item["evidence_source"])
            records[key] = item
    if records.keys() != interfaces.keys():
        raise ValueError("Fleet result IDs differ from the interface catalog")
    if not records:
        raise ValueError("Empty instrument catalog")
    return sorted(records.values(), key=lambda r: (r["manufacturer"].casefold(), r["model"].casefold(), r["id"]))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>Instrument simulations | OpenRSI</title>
<style>
* {box-sizing:border-box}
:root {font-family:system-ui,-apple-system,sans-serif;color:#1d2c29;background:#f6f7f4;line-height:1.5}
body {margin:0} header {background:#183832;color:#fff;padding:1.6rem clamp(1rem,4vw,4rem)}
h1 {font-size:clamp(1.7rem,4vw,2.4rem);margin:0;letter-spacing:-.045em;font-weight:650}
header p {font-variant-numeric:tabular-nums;margin:.25rem 0 0;color:#d2e8df} header a {color:inherit}
main {max-width:96rem;margin:auto;padding:1rem clamp(1rem,4vw,4rem) 3rem}
.filters {display:grid;grid-template-columns:2fr repeat(3,minmax(9rem,1fr));gap:.8rem;margin:.55rem 0 1.4rem}
label {display:grid;gap:.3rem;font-size:.85rem;font-weight:650}
input,select,button {font:inherit;color:inherit} input,select {min-width:0;border:1px solid #99a9a0;border-radius:.35rem;
background:white;padding:.55rem .7rem;font-weight:450;font-size:1rem}
button,a,summary {touch-action:manipulation} button,summary {cursor:pointer} a {color:#115d55}
:focus-visible {outline:3px solid #176ebb;outline-offset:2px}
.columns {display:grid;grid-template-columns:minmax(17rem,1fr) minmax(0,2.2fr);gap:1.2rem;align-items:start}
nav,article {background:white;border:1px solid #d4dcd5;border-radius:.5rem;overflow-wrap:anywhere}
nav {padding:1rem} nav h2 {font-size:1rem;margin:0} #count {color:#46594f;font-size:.87rem;margin:.15rem 0 .7rem}
.record {display:block;text-align:left;width:100%;border:0;border-top:1px solid #e3e8e2;background:white;padding:.58rem .7rem;
font-weight:620} .record[aria-current=true] {background:#e5f1e8;box-shadow:inset 3px 0 #357359}
.record small {display:block;font-weight:450;color:#475a51}
.pager {display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin-top:.8rem}
.pager button {background:#f5f7f3;border:1px solid #aab8ad;border-radius:.3rem;padding:.3rem .6rem}
.pager button:disabled {color:#777;cursor:default} .pager small {color:#405749}
article {padding:clamp(1rem,2vw,2rem)} article>h2 {margin:0;font-size:clamp(1.45rem,3vw,2rem);line-height:1.2}
.meta {color:#455b50;margin:.4rem 0}.identifier,code {font: .87rem ui-monospace,SFMono-Regular,Consolas,monospace}
.identifier {color:#4d6656} h3 {margin:1.5rem 0 .5rem;font-size:1.12rem} p {margin:.5rem 0}
dl {margin:.35rem 0;display:grid;grid-template-columns:minmax(7rem,9rem) minmax(0,1fr);gap:.35rem .9rem}
dt {color:#41574d} dd {margin:0} ul {padding-left:1.4rem} .routes {padding-left:1.25rem}
.routes li {border-top:1px solid #e2e9e1;padding:.55rem 0} .routes p,.routes dl {font-size:.9rem;margin:.2rem 0}
.stats {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.5rem;margin:.6rem 0}
.stats div {background:#f0f5ef;border-radius:.3rem;padding:.55rem}.stats dt {font-size:.8rem}.stats dd {font-weight:650;font-size:1.25rem}
code {background:#f3f4f1;border-radius:.3rem;padding:.5rem;display:block;white-space:pre-wrap}
summary {font-weight:600;color:#195f4e} noscript {display:block;background:white;padding:1rem}
@media(max-width:850px){.filters{grid-template-columns:1fr 1fr}.columns{grid-template-columns:minmax(13rem,1fr) minmax(0,1.8fr)}}
@media(max-width:640px){.columns{grid-template-columns:1fr}#choices{max-height:13rem;overflow:auto}.stats{grid-template-columns:1fr 1fr}
article dl:not(.stats){grid-template-columns:1fr;gap:0}article dd{margin-bottom:.4rem}}
@media(max-width:420px){.filters{grid-template-columns:1fr}}
</style></head><body>
<header><h1>OpenRSI instrument simulations</h1><p id="overview"></p><p><a href="https://di-omics.github.io/autonomous-lab-instruments/#hall">Instrument Hall</a></p></header>
<noscript>Enable JavaScript in this local file to search the instrument records.</noscript>
<main>
<form class="filters" aria-label="Filter instruments">
<label>Search instruments<input id="query" type="search" placeholder="Model, manufacturer or driver"></label>
<label>Domain<select id="domain"></select></label><label>Interface status<select id="interface_status"></select></label>
<label>Simulation result<select id="status"></select></label></form>
<div class="columns"><nav aria-label="Instrument results"><h2>Instruments</h2><p id="count" role="status"></p>
<div id="choices"></div><div class="pager"><button id="prev" type="button">Previous</button><small id="page"></small>
<button id="next" type="button">Next</button></div></nav>
<article id="detail" aria-label="Selected instrument" tabindex="-1"></article></div></main>
<script id="fleet-data" type="application/json">__RECORDS__</script>
<script>
'use strict';
const rows=JSON.parse(document.getElementById('fleet-data').textContent);
const el=id=>document.getElementById(id);
function element(tag,text,cls) {
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
const human=value=>value.replaceAll('_',' ');
const fmt=value=>value.toLocaleString('en-US');
const title=r=>r.model.toLowerCase().startsWith(r.manufacturer.toLowerCase()+' ')?r.model:r.manufacturer+' '+r.model;
const fields=['domain','interface_status','status'];
const labels={domain:'All domains',interface_status:'All interfaces',status:'All results'};
for(const field of fields) {
  el(field).add(new Option(labels[field],''));
  for(const value of [...new Set(rows.map(r=>r[field]))].sort())el(field).add(new Option(human(value),value));
}
const index=new Map(rows.map(r=>[r.id,[r.id,r.manufacturer,r.model,r.device_type,r.domain,r.model_family,r.modeled_operation,
  r.scope,r.local_adapter,r.plan.track,...r.routes.map(t=>t.name)].join(' ').toLowerCase()]));
const perPage=12;
let page=0,selected='',matches=[];
el('overview').textContent=fmt(rows.length)+' instruments · '+fmt(rows.reduce((n,r)=>n+r.seeded_episodes,0))+' synthetic episodes';
function link(url,label) {
  if(!url)return element('span',label);
  const a=element('a',label);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;
}
function facts(target,entries) {
  const dl=element('dl');
  for(const [label,value] of entries)if(value){dl.append(element('dt',label),element('dd',value));}
  target.append(dl);
}
function renderDetail(r) {
  const d=el('detail');d.replaceChildren();
  if(!r){d.append(element('h2','No matching instruments'),element('p','Change a filter or clear the search.'));return;}
  d.append(element('h2',title(r)),element('p',r.id,'identifier'),
    element('p',[r.device_type,human(r.domain),human(r.inventory)].filter(Boolean).join(' · '),'meta'));
  d.append(element('h3','Simulation result'));
  const stats=element('dl',undefined,'stats');
  for(const [field,label] of [['seeded_episodes','Episodes'],['passed','Passed'],['false_accepts','False accepts'],['unnecessary_holds','Unnecessary holds']]){
    const tile=element('div');tile.append(element('dt',label),element('dd',fmt(r[field])));stats.append(tile);
  }
  d.append(stats);
  facts(d,[['Run status',human(r.status)],['Model family',human(r.model_family)],['Model scope',human(r.model_scope)],
    ['Modeled operation',r.modeled_operation],['Assumptions',r.model_assumptions]]);
  if(r.evidence_source)d.append(link(r.evidence_source,'Instrument reference'));
  d.append(element('h3','Interface evidence'));
  facts(d,[['Status',human(r.interface_status)],['Scope',r.scope],['External contract gap',r.exact_external_contract_unresolved?'Flagged in the register':'No additional flag in the register'],
    ['Local adapter',r.local_adapter]]);
  const sources=element('details');sources.append(element('summary','Sources and access ('+r.routes.length+')'));
  const routes=element('ol',undefined,'routes');
  for(const route of r.routes){
    const li=element('li');li.append(link(route.url,route.name),element('p',route.scope));
    facts(li,[['Route',human(route.role)],['Access',route.access],['License',route.license],['Transport',route.transport],
      ['Origin',human(route.origin)],['Source row',route.source_row],['Revision',route.revision]]);
    routes.append(li);
  }
  sources.append(routes);d.append(sources,element('h3','Gaps and driver roadmap'));
  const gaps=element('ul');for(const gap of r.gaps)gaps.append(element('li',gap));d.append(gaps);
  facts(d,[['Track',r.plan.track],['Prerequisite',r.plan.prerequisite],['First adapter',r.plan.first_adapter],
    ['Reference artifact',r.plan.reference_artifact],['Bench acceptance',r.plan.bench_acceptance]]);
  d.append(element('h3','Replay from the instrument-twins folder'),element('code','python3 run.py fleet demo '+r.id+' --scenario transient'));
}
function render() {
  const choices=el('choices');choices.replaceChildren();
  const pages=Math.ceil(matches.length/perPage);
  el('prev').disabled=page===0;el('next').disabled=page+1>=pages;
  el('page').textContent=pages?(page+1)+' / '+pages:'';
  el('count').textContent=fmt(matches.length)+' of '+fmt(rows.length)+' instruments';
  for(const r of matches.slice(page*perPage,(page+1)*perPage)){
    const b=element('button',title(r),'record');b.type='button';
    b.setAttribute('aria-current',String(r.id===selected));b.append(element('small',human(r.domain)));
    b.onclick=()=>{selected=r.id;render();el('detail').focus();};
    choices.append(b);
  }
  renderDetail(matches.find(r=>r.id===selected));
  const fragment=selected?'#'+selected:'';
  if(location.hash!==fragment)history.replaceState(null,'',fragment||'#');
}
function filter(initial=''){
  const terms=el('query').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  matches=rows.filter(r=>fields.every(f=>!el(f).value||el(f).value===r[f])&&terms.every(t=>index.get(r.id).includes(t)));
  const i=matches.findIndex(r=>r.id===initial);
  page=i<0?0:Math.floor(i/perPage);selected=matches[Math.max(0,i)]?.id||'';
  render();
}
function changePage(offset){page+=offset;selected=matches[page*perPage].id;render();}
el('prev').onclick=()=>changePage(-1);el('next').onclick=()=>changePage(1);
el('query').oninput=()=>filter();for(const f of fields)el(f).onchange=()=>filter();
document.querySelector('form').onsubmit=event=>event.preventDefault();
filter(location.hash.slice(1));
</script></body></html>
"""


def write_viewer(results, catalog, destination):
    records = load_records(results, catalog)
    data = json.dumps(records, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    destination.write_text(PAGE.replace("__RECORDS__", data), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "catalog", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    write_viewer(args.results, args.catalog, args.destination)
