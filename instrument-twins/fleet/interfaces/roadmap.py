"""Route-specific implementation paths and device-family acceptance evidence."""

# Evidence required from the host and the independent comparator for an initial
# reader. A listed reference is a proposed fixture, never a claim of support.
EVIDENCE = {
    "plate_reader": ("a native reference-plate export with well, units and timestamps",
                     "match well identity, orientation, units and certified reference intervals"),
    "thermal": ("a timestamped temperature or heater-status log with units",
                "compare an idle temperature reading and settling trace with a calibrated independent probe"),
    "motion": ("a recorded position or station-occupancy observation and an independent image",
               "verify the target station and observation time against an independently timestamped empty-carrier image"),
    "storage": ("a native slot inventory or door-status export with its acquisition time",
                "match a uniquely marked empty carrier to its location and reject a stale inventory"),
    "plate_station": ("a device-state or job-completion record and timestamped inspection of a blank carrier",
                      "match the status and carrier identity to independent inspection, including an interrupted record"),
    "liquid": ("a native job-status record, volume units if exported, and a reference balance reading",
               "compare the job identity and, when appropriate, the reported water quantity with an independent mass reference"),
    "separation": ("a vendor-native reference chromatogram or detector trace with run ID, axis and units",
                   "match run identity and units to a reference export and compare reference-peak locations"),
    "spectrum": ("a vendor-native reference spectrum or instrument QC export with axis, units and run ID",
                 "match units, timestamp and reference features against an independently identified standard"),
    "imaging": ("a reference-target image with acquisition metadata and the native identifier",
                "compare target identity, orientation, frame order and scale with a reference slide or phantom"),
    "cytometry": ("an exported reference-bead event table or native acquisition with channel labels",
                  "match the run, channel names, event count and reference distribution to the native export"),
    "result": ("an existing non-biological QC result with run identifier, software version and timestamp",
               "match a held-back native export against its reference record and reject stale or truncated data"),
    "spinner": ("a timestamped speed or stopped-state report for an unloaded instrument",
                "compare the observed stopped state or reference speed with independent observation"),
    "chem": ("a blank-run instrument log or sensor readback with units and a timestamp",
             "match the reported status and one reference measurement to an independent instrument or display"),
    "weigh": ("a native weight or measurement record with stable-state flag and units",
              "compare readings from an identified reference mass and reject an unsettled observation"),
    "barcode": ("a captured identifier read and a known reference label with a second label as a negative",
                "match the expected label exactly and reject missing, duplicate and wrong-label records"),
    "track": ("a timestamped inert-target trajectory and an independently recorded position trace",
              "match the observed trajectory, timestamps and axis conventions to the reference"),
    "resistance": ("a resistance result from a known electrical reference and its channel and units",
                   "compare the reported channel and value with a known test load"),
    "calorimetry": ("a previously acquired calibration thermogram with time or temperature axis, units and native run ID",
                    "compare baseline and reference transition or calibration-peak units with the native thermogram"),
    "gravimetry": ("a previously acquired calibration trace with mass units, temperature axis and native run ID",
                   "compare the reference mass, acquisition times and axis units with the native trace"),
    "rheology": ("an exported viscosity-reference record with geometry and unit metadata",
                 "compare units and reported viscosity with the certificate for the reference fluid"),
    "binding": ("an existing reference sensorgram with native run, channel, time and response units",
                "match channel identity, baseline and the reference trace to the independently saved native result"),
    "fluorimetry": ("an existing instrument QC fluorescence trace with channel names, units and temperature axis",
                    "compare native channel and reference transition location against the saved QC trace"),
    "generic": ("a timestamped identity or device-state observation, with the units for any value used",
                "compare a held-back observation with the device display or a native export and reject mismatched identity"),
}

ARCH = {}
for kind, names in {
    "plate_reader": "plate_reader",
    "thermal": "thermocycler dissolution_bath",
    "motion": "scara_plate_mover six_axis_arm mobile_manipulator",
    "storage": "sample_store incubator_store plate_hotel_stacker",
    "plate_station": "plate_station",
    "liquid": "gantry_liquid_handler benchtop_pipettor reagent_dispenser acoustic_dispenser bottle_station",
    "separation": "chrom_system lc_stack",
    "spectrum": "mass_spec nmr",
    "imaging": "microscope hcs_imager imaging_cabinet slide_instrument",
    "cytometry": "flow_cytometer",
    "result": "sequencer",
    "spinner": "centrifuge",
    "chem": "chem_benchtop",
}.items():
    ARCH.update(dict.fromkeys(names.split(), kind))

FAMILIES = {}
for kind, names in {
    "plate_reader": "plate_absorbance_qc",
    "thermal": "circulator_reference_probe heracell_temperature_readback",
    "separation": "lc_chromatogram",
    "spectrum": "optical_spectrum",
    "imaging": "brightfield_time_lapse light_sheet_stack planar_optical_image ultrasound_cine",
    "cytometry": "cytometer_bead_reference",
    "calorimetry": "dsc itc biomolecular_dsc",
    "gravimetry": "tga",
    "rheology": "rheometer",
    "binding": "spr bli",
    "fluorimetry": "nanodsf",
    "resistance": "potentiostat barrier_resistance_reference",
    "track": "activity_frame_reference",
}.items():
    FAMILIES.update(dict.fromkeys(names.split(), kind))
# Core-lab fixtures reuse the evidence kinds above.
FAMILIES.update(
    dispense_gravimetry="liquid", block_temperature="thermal", chamber_temperature="thermal", cryo_temperature="thermal",
    rotation_speed="spinner", particle_count="result", bead_population="cytometry", fluorescence_standard="result",
    absorbance_standard="result", fragment_ladder="result", size_standard="result", mass_calibration="result",
    image_target="imaging", binding_trace="binding", check_weight="weigh", water_resistivity="generic",
    electrical_delivery="generic", holder_seating="generic", section_thickness="generic")

DOMAIN = {"genomics": "result", "cell_culture_seeding": "result", "thermal_shaking": "thermal",
          "incubation": "thermal", "analytical_lcms": "separation", "imaging": "imaging",
          "flow_cytometry": "cytometry", "biophysics_other": "result", "arms_rails": "motion",
          "sample_storage": "storage", "plate_logistics": "plate_station",
          "readers": "result", "chemistry_compound_mgmt": "chem"}


def make_plan(entry):
    model = entry["manufacturer"] + " " + entry["model"]
    status = entry["interface_status"]
    steps = {
        "no_native_interface": (
            "Instrument an external observer",
            "Identify the installed fixture and its host, rack or nest. Photograph its reference marks and record its identity.",
            "Represent the fixture in its host's occupancy or observation adapter. If it has no host, record a sensor observation.",
            "Verify correct and incorrect fixture placement using an independent observation."),
        "contract_unpublished": (
            "Obtain the exact interface contract",
            "Request the versioned command/response or SDK reference, entitlement and minimum supported firmware from the listed vendor.",
            "Choose the first documented status or identity call. Preserve raw responses and implement a replay parser before connecting a unit.",
            None),
        "model_match_required": (
            "Resolve the model or firmware match",
            "Obtain the installed controller/firmware and compare it with the named driver's explicit compatibility list.",
            "Request a benign identity response from the host or vendor. Verify the exact model before adapting a sibling or family interface.",
            None),
        "vendor_software_only": (
            "Obtain an automation or export contract",
            "Record the installed host software and edition. Request the matching integration manual, SDK or supported export schema.",
            "Start with a read-only parser for a known reference export. Add a native status method when its interface is documented.",
            None),
        "interface_unverified": (
            "Identify a supported interface",
            "Collect the exact variant, firmware, controller software, available interface options and the manufacturer's integration reference.",
            "Identify the first supported read-only state or export operation and write a parser from two labeled fixtures.",
            None),
        "result_file_only": (
            "Implement or extend a file adapter",
            "Obtain the documented native format version, a complete reference file and a deliberately incomplete fixture.",
            "Parse file identity, read time and units. To add device control, request a separate instrument API and hardware entitlement.",
            None),
        "host_exchange": (
            "Implement the host result exchange",
            "Confirm the analyzer and LIS revisions and obtain a de-identified or synthetic host result fixture.",
            "Implement receipt of one result and reject a mismatched specimen or duplicate message. Request a separate device contract for mechanical control.",
            None),
        "monitoring_api": (
            "Implement or verify monitoring",
            "Confirm the service revision and read-only access, and obtain two timestamped records for the same instrument.",
            "Read one stored status record, match its run or device ID and reject stale reads. Request a device-side contract for actuation.",
            None),
        "results_api": (
            "Implement or verify the results reader",
            "Confirm the installed result service version, required entitlement, response schema and read-only access for this model.",
            "Replay one stored result by its native identifier. Request a separate acquisition contract before adding instrument commands.",
            None),
        "device_readback": (
            "Verify the read-only interface",
            "Freeze model, firmware, unit identity and interface revision, and obtain a native or display reading from the same unit.",
            "Compare a fresh readback with the native record and exercise timeout and malformed-response handling.",
            None),
        "licensed_integration": (
            "Qualify the named middleware driver",
            "Match the installed software and instrument edition to the linked integration guide. Confirm access to the named driver.",
            "Use the documented status or result capability, or replay a host-provided status export if the driver only schedules a job.",
            None),
        "device_route_listed": (
            "Qualify a scoped device adapter",
            "Pin the linked driver or SDK release, check the supported controller and model, and identify the relevant module.",
            "Wrap the smallest documented observation. Test normal, missing and malformed responses before a host session.",
            None),
    }
    track, requirement, first, acceptance = steps[status]
    family = entry["reference_family"]
    source, check = EVIDENCE[family]
    if acceptance:
        reference_artifact = "timestamped external observation of the fixture identity and location"
    else:
        acceptance = "With the host, " + check + ". Retain the raw record, identity, time and verdict."
        reference_artifact = source
    preferred = {
        "contract_unpublished": ("api_announcement", "hall_reference"),
        "model_match_required": ("family_lead", "dossier_review", "hall_reference"),
        "vendor_software_only": ("vendor_software", "manual_export", "vendor_stack_driver", "hall_reference"),
        "licensed_integration": ("scheduler_driver",),
        "results_api": ("results_api",),
        "result_file_only": ("file_parser", "hall_reference"),
        "device_readback": ("local_readback", "hall_reference"),
        "device_route_listed": ("device_api", "local_device_adapter", "plr_api", "hall_reference"),
    }.get(status, ("hall_reference", "product_reference", "row_evidence"))
    anchor = next((r for kind in preferred for r in entry["routes"] if r["role"] == kind), entry["routes"][0])
    transport = sorted({part for r in entry["routes"] for part in r.get("transport", "").split(", ") if part})
    return {"track": track, "starting_reference": anchor["name"], "starting_url": anchor["url"],
            "known_transport_leads": ", ".join(transport), "prerequisite": f"For {model}, " + requirement[0].lower() + requirement[1:],
            "first_adapter": first, "reference_artifact": reference_artifact, "bench_acceptance": acceptance}
