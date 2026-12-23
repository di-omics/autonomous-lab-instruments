# N-of-1 ASO workcell

[Open the simulation](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/) · [Linear rail](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/#rail) · [Mobile concept](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/#mobile)

**Two reports agree. Do they count as two observations?** This interactive illustration follows a fictional evidence review for an individual antisense oligonucleotide (ASO) program. A scripted agent counts two files. A reviewer asks where each came from.

![The illustrated room with two YAM arms on a rail](rail.jpg)

## Try the review

1. Select a readout to see its instrument and the limits of the record. The five views cover qPCR, ddPCR, RNA sequencing, flow cytometry and a functional readout.
2. Choose **Compare reports** and follow the first call and the critique. Use **View trace** to see what was available at each step. **Save trace** downloads that snapshot as JSON.
3. In **Revision**, change the source record. Go back one chapter to see why the original call remains unsupported even in the ending where it turns out to be correct.
4. Select **YAMs** and switch between **Linear rail** and **I2RT mobile**. The camera and platform change while the evidence stays the same.

| Source record | What the reviewer can justify |
| --- | --- |
| Same source | Count the original observation once. |
| Distinct | Forward two distinct records for expert review. Their origin alone cannot establish statistical independence. |
| Wrong ID | Set the mismatched record aside for reconciliation. |
| Missing | Leave the count unresolved. Missing evidence cannot establish duplication. |

## Scope

This is a scripted teaching example by Di Hu. All records are fictional. It illustrates evidence review in a proposed workcell. It contains no patient data, operating protocol, treatment recommendation, model performance result or physical validation. The YAM shells are adapted from I2RT artwork. The rail, mobile lift, base and indicator states are illustrative. The scene does not operate equipment, simulate contact forces or establish reachability.

The source includes all four endings. The exported trace shows only the selected chapter's evidence and earlier events. This open example is unsuitable as a hidden evaluation.

## Run locally

From the repository root, run `python3 -m http.server 8000 --bind 127.0.0.1` and visit [the local viewer](http://127.0.0.1:8000/functional-units/aso/). Use a current browser with WebGL 2 for the interactive scene. If 3D is unavailable, the evidence review remains available with still images. All assets load from this site.

Run `node functional-units/aso/check.cjs` with Node.js 20 or newer for the offline evidence and asset checks. No package installation or model key is required.

- [evidence.js](evidence.js) defines the fictional records and the scope of each decision.
- [case.js](case.js) displays the review and exports snapshots.
- [room.js](room.js) and [visual/](visual/) render the scene. [shapes.json.gz](shapes.json.gz) contains a gzipped Three.js object graph of the display geometry.
- [NOTICES.txt](NOTICES.txt) contains the third-party licenses.
