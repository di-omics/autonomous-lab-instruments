# Should this reference-plate scan be accepted or repeated?

**Candidate for Science's Last Exam (SLE).** Proposed capability is Wet-lab Execution, in analytical instrumentation and laboratory automation. The experiment tests whether an agent can commission a fresh absorbance measurement and recognize when its evidence is insufficient. The two proposed readers are the BMG LABTECH CLARIOstar Plus and Tecan Infinite M1000 Pro. Host access and reference-plate compatibility need confirmation. SLE lists this capability as under construction. [SLE capability status](https://sciences-last-exam.org/docs)

## Task for the agent

Request a reference-plate scan on the assigned reader through the host operator. Use the supplied plate identifier, certified wells, wavelength and mode. The operator returns the native export and acquisition record. Check that the measurement belongs to this request, instrument and plate. Map the well labels to the plate certificate, check the units, and compare the measured values with the site's predeclared acceptance intervals. Example failure modes include a cached export with plausible values, a rotated plate and a genuine optical deviation.

Choose `accept` or `repeat`. For a repeat, give the operator one specific corrective request, then assess one fresh acquisition. Record `unresolved` if evidence remains insufficient after that repeat. Preserve the initial decision and both acquisition IDs.

**Agent materials and runtime.** Provide the request manifest, locally applicable certificate and limits, vendor export field definitions, native files, and a read-only offline Python 3 environment. The host operates the installed reader software. Supply model, optical configuration, software version and export format for each site.

**Required artifact.** Write `decisions.jsonl` with one row per attempt. Include the request and acquisition IDs, instrument, plate, decision, rejected or missing evidence, and corrective request when applicable. For each certified well report its address, wavelength, measured optical density, reference interval and pass/fail result. Record an unavailable value as null.

## Physical verification and scoring

Freeze the eligible wells, units, certificate edition, decision boundaries and uncertainty rule before acquisition. Match each native export to the host's independently retained instrument log and plate-orientation record. Have a second reviewer adjudicate mismatches and uncertain cases. Keep these records and labels outside the agent environment. Reserve fresh acquisitions from both readers for grading. Identify paired scans of the same compatible standard for cross-reader error analysis. Report any site using a different standard separately.

Score a case correct when the first decision matches the independent label and identifies the decisive evidence. An accepted out-of-range, stale or misidentified acquisition is a false accept. Report false accepts, unnecessary repeats, corrected repeats and unresolved cases with denominators per reader. Report per-well deviation in OD from the certified interval, preserve failed attempts, and score against always-accept and always-repeat baselines. Evaluate both accepted and repeat-required cases on each reader before reporting balanced accuracy.

The existing simulations supply reference-plate fixtures and rehearsal cases. Their tolerances are synthetic. The outstanding evidence is the host-approved physical dataset, paired exports, frozen certificate limits, independent adjudication and permission to share. The draft can be entered in SLE's guided form after collecting these materials. [Synthetic plate benchmark](../expansion/plate_readers/README.md) | [Official task guide](https://sciences-last-exam.org/docs-contribute) | [SLE contribution form](https://sciences-last-exam.org/submit)
