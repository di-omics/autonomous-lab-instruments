# ASO workcell

[Open the simulation](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/) · [Linear rail](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/#rail) · [Mobile concept](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/#mobile)

**Two reports agree. Do they count as two observations?** This interactive illustration follows a fictional evidence review for an antisense oligonucleotide (ASO) program. A scripted agent counts two files. A reviewer asks where each came from.

![The illustrated room with two YAM arms on a rail](rail.jpg)

## Follow the 384-well screening plate

Choose **Play handoff** on the room view. The first YAM takes the shallow 384-well SBS screening plate labeled 07 from the deck to a shared dock. The second YAM collects it only if the scripted identity check passes. Choose a step to pause there, switch between rail and mobile, or use **Records** to see the evidence available so far.

| Replay | What happens at the dock |
| --- | --- |
| [Matched](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/?play=1#rail) | One dock entry and a current image record both identify 07. The empty plate reaches the reader tray. |
| [Lost reply](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/?play=1&scenario=silent#mobile) | The same two records agree despite a missing arm reply. The first transfer happens once. |
| [ID conflict](https://di-omics.github.io/autonomous-lab-instruments/functional-units/aso/?play=1&scenario=conflict#rail) | The entry says 07 and the image record says 09. The plate stays at the dock. |

**Your call** pauses just before the scripted decision. Compare choosing to hold with proposing an unsupported action that a safeguard blocks. Both can end in a hold. **Reconsider** lets you keep or change your choice after the explanation. **Save decision** records both calls if you made two. The film follows its own script regardless of the viewer's choice.

The empty white plate uses the hall’s 16 × 24 grid and shallow 127.76 × 85.48 × 14.35 mm body. Select **Your call** for a close-up of rows A to P and columns 1 to 24. Both arms grip the long sides. The plate rests on the black dock between carries. The jaw pads, contacts and movements are keyframed artwork. Physical fit, grip forces and clearance have not been validated.

Times are positions in a silent 22-second animation. The conflict ends at 11.8 seconds. The image IDs and receipts are fictional records, independent of the rendered pixels. No camera inference or equipment control takes place. A successful transfer alone says nothing about the two reports.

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

From the repository root, run `python3 -m http.server 8000 --bind 127.0.0.1` and visit [the local viewer](http://127.0.0.1:8000/functional-units/aso/). Use a current browser with WebGL 2 for the interactive scene. If 3D is unavailable, the evidence review uses still images and the handoff uses a 2D diagram. With reduced motion enabled, playback starts paused. All assets load from this site.

Run `node functional-units/aso/check.cjs` with Node.js 20 or newer for the offline evidence and asset checks. No package installation or model key is required.

- [evidence.js](evidence.js) defines the fictional records and the scope of each decision.
- [case.js](case.js) displays the review and exports snapshots.
- [playback.js](playback.js) defines the scripted events, evidence cutoffs, viewer choices and explanations.
- [timeline.js](timeline.js) presents the controls and records. [theatre.js](theatre.js) animates the illustrated arms, trays and plate.
- [room.js](room.js) and [visual/](visual/) render the scene. [shapes.json.gz](shapes.json.gz) contains a gzipped Three.js object graph of the display geometry.
- [NOTICES.txt](NOTICES.txt) contains the third-party licenses.
