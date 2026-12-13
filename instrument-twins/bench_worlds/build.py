"""Assign one instrument class to every catalog entry and write classes.json and twins.tsv.

The rules read the catalog's device type, then its aisle. A class describes what
this kind of instrument does. It is not the maker's command set.
"""

import csv
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
HALL = HERE.parents[1] / "data/inventory.json"

# key | name | carrier | kind | quantity | unit | three nominal values | tolerance (relative, absolute)
# | run seconds | persistent fault | bias (relative, absolute) | open load close start read stop unload
TABLE = """
pipetting|Liquid handler|plate|setting|dispensed volume|uL|10 50 200|0.06 0|40|partial tip clog|-0.3 0|clear_deck_position load_labware confirm_deck dispense read_dispensed_volume stop_dispense unload_labware
dispensing|Reagent dispenser|plate|setting|dispensed volume|uL|1 10 50|0.06 0|20|air in the line|-0.3 0|open_stage load_plate prime_line dispense read_dispensed_volume stop_dispense unload_plate
washing|Plate washer|plate|setting|residual volume|uL|2 5 10|0.2 0|60|blocked aspiration needle|1.5 0|release_plate load_plate prime_washer wash read_residual_volume stop_wash unload_plate
plate_reading|Plate reader|plate|sample|reference well signal|OD|0.3 0.8 1.5|0.05 0.01|45|detector gain loss|-0.3 0|open_drawer load_plate close_drawer read_plate get_result stop_read unload_plate
imaging|Imager|sample holder|sample|reference target intensity|a.u.|400 1200 2400|0.08 0|60|illumination loss|-0.5 0|open_stage load_sample focus acquire get_image_metrics stop_acquisition unload_sample
cytometry|Flow cytometer|tube|sample|reference bead peak|a.u.|1000 8000 30000|0.08 0|60|fluorescence gain drift|0.4 0|release_tube load_tube prime_fluidics acquire get_event_summary stop_acquisition unload_tube
cell_counting|Cell counter|slide|sample|cell concentration|1e6 cells/mL|0.5 1.2 3|0.1 0|30|focus offset that hides cells|-0.4 0|open_chamber load_slide close_chamber count get_count stop_count unload_slide
thermal_cycling|Thermal cycler|plate|setting|block temperature|deg C|55 72 95|0 0.5|90|block sensor offset|0 2|open_lid load_plate close_lid run_step read_block_temperature abort_run unload_plate
incubation|Incubator|plate|setting|chamber temperature|deg C|25 30 37|0 0.5|600|chamber sensor offset|0 2.5|open_door load_plate close_door hold_temperature read_chamber_temperature stop_hold unload_plate
heating|Heating or cooling module|plate|setting|block temperature|deg C|4 25 60|0 0.5|180|contact loss under the plate|0 -3|clear_block load_plate seat_plate hold_temperature read_block_temperature stop_hold unload_plate
shaking|Shaker|plate|setting|shaking speed|rpm|200 500 1000|0.03 0|60|slipping drive|-0.25 0|unlock_plate load_plate lock_plate start_shaking read_speed stop_shaking unload_plate
centrifugation|Centrifuge|balanced rotor load|setting|relative force|x g|300 1000 3000|0.03 0|300|drive speed shortfall|-0.25 0|open_lid load_rotor close_lid spin read_force stop_spin unload_rotor
storage|Automated store|rack|identity|item at the port|id|0 0 0|0 0|45|unreadable position|0 0|open_port present_item close_port cycle_inventory read_inventory stop_cycle retrieve_item
moving|Carrier transport|carrier|identity|carrier at the target|id|0 0 0|0 0|15|target sensor sees nothing|0 0|open_gripper grip_carrier confirm_grip move_to_target read_target_sensor stop_motion release_carrier
plate_processing|Plate processing station|plate|identity|processed plate|id|0 0 0|0 0|20|process check never confirms|0 0|open_station load_plate close_station process_plate read_process_check stop_process unload_plate
scanning|Code reader|labeled card|identity|decoded label|id|0 0 0|0 0|3|label never decodes|0 0|clear_view present_label aim scan read_code stop_scan remove_label
weighing|Balance|check weight|sample|mass|g|1 20 100|0 0.002|8|span drift|0 0.05|open_draft_shield place_weight close_draft_shield weigh read_weight cancel_weighing remove_weight
chromatography|Chromatography system|vial|sample|reference peak time|min|2.5 6 11|0.02 0|900|pump flow error|0.15 0|open_sampler load_vial equilibrate inject get_peak_table stop_flow unload_vial
spectrometry|Spectrometer|sample holder|sample|reference peak position|% of scale|20 50 80|0 0.5|120|axis calibration shift|0 4|open_source load_sample tune acquire get_spectrum stop_acquisition unload_sample
binding|Binding instrument|sample plate|sample|reference response|relative units|50 200 800|0.05 0|600|sensor surface loss|-0.4 0|open_sampler load_sample stabilize_baseline run_cycle get_trace_summary stop_cycle unload_sample
thermal_analysis|Calorimeter or thermal analyzer|reference pan|sample|reference transition|deg C|60 110 157|0 1|900|temperature axis offset|0 6|open_cell load_reference close_cell run_scan get_thermogram stop_scan unload_reference
particle_sizing|Particle analyzer|cuvette|sample|reference particle size|nm|60 100 200|0.05 0|120|temperature or optics bias|0.3 0|open_chamber load_cuvette close_chamber measure get_size_result stop_measurement unload_cuvette
material_testing|Physical property analyzer|reference sample|sample|reference property|% of certificate|90 100 110|0.03 0|180|zero offset|0.15 0|raise_probe load_reference lower_probe measure get_result stop_measurement unload_reference
electrochemistry|Electrochemical or electrical analyzer|reference cell|sample|reference load|% of certificate|90 100 110|0.03 0|60|lead resistance|0.2 0|disconnect_cell connect_reference check_contact measure get_result stop_measurement remove_reference
electrophoresis|Electrophoresis instrument|sample strip|sample|reference fragment size|bp|100 500 1500|0.08 0|600|migration shift|0.3 0|open_lid load_samples close_lid run_separation get_size_table stop_run unload_samples
extraction|Nucleic acid extractor|cartridge|sample|control recovery|ng|100 500 1000|0.15 0|1200|poor bead capture|-0.6 0|open_door load_cartridge close_door run_extraction get_run_report stop_run unload_cartridge
digital_pcr|Digital PCR system|plate|sample|control concentration|copies/uL|50 500 2000|0.1 0|1800|partition misclassification|-0.4 0|open_tray load_plate close_tray run_assay get_partition_counts stop_run unload_plate
sequencing|Sequencer|flow cell|sample|control read quality|% Q30|85 90 94|0 3|3600|optics fouling|0 -20|open_bay load_flow_cell close_bay run_control get_run_metrics stop_run unload_flow_cell
library_prep|Sample preparation system|cartridge|sample|control yield|ng|20 50 100|0.15 0|1800|blocked channel|-0.6 0|open_door load_cartridge close_door run_preparation get_run_report stop_run unload_cartridge
synthesis|Reactor or synthesizer|vessel|setting|vessel temperature|deg C|25 60 90|0 1|600|uneven heat transfer|0 6|open_vessel charge_vessel close_vessel heat_and_stir read_vessel_temperature stop_reaction discharge_vessel
evaporation|Evaporator or dryer|sample tube|setting|bath temperature|deg C|30 40 50|0 1|600|heater overshoot|0 5|open_chamber load_tube close_chamber evaporate read_bath_temperature stop_evaporation unload_tube
fluid_control|Temperature circulator|test loop|setting|bath temperature|deg C|15 25 40|0 0.3|600|bath sensor offset|0 1.6|open_loop connect_loop fill_loop circulate read_bath_temperature stop_circulation disconnect_loop
pressure_control|Pump or pressure controller|test line|setting|line pressure|mbar|100 300 800|0.03 0|60|small leak|0.25 0|vent_line connect_line close_vent regulate read_pressure stop_pump disconnect_line
cryostorage|Cryogenic freezer|rack|sample|vapor temperature|deg C|-190 -185 -180|0 3|900|nitrogen supply loss|0 25|open_lid store_rack close_lid monitor read_vapor_temperature stop_monitor retrieve_rack
water|Water purification system|vessel|sample|water resistivity|MOhm cm|18.2 18.2 18.2|0 0.3|60|ion breakthrough|0 -6|open_outlet place_vessel recirculate dispense read_resistivity stop_dispense remove_vessel
electroporation|Electroporator or blotter|cassette|setting|delivered voltage|V|20 1000 1700|0.03 0|10|undercharge|-0.3 0|open_dock load_cassette check_contact deliver_pulse read_delivered_voltage cancel_pulse unload_cassette
dissociation|Homogenizer or dissociator|tube|setting|mixing speed|rpm|500 1500 3000|0.03 0|60|slipping drive|-0.25 0|open_head load_tube lock_tube run_program read_speed stop_program unload_tube
cell_separation|Cell or vesicle separator|tube|sample|target recovery|%|70 80 90|0.05 0|300|column overload|-0.4 0|release_tube load_tube prime_column separate get_run_report stop_separation unload_tube
sectioning|Microtome|tissue block|setting|section thickness|um|5 10 20|0.1 0|10|feed backlash|0.4 0|release_clamp mount_block lock_clamp cut_section read_section_thickness stop_cut remove_block
slide_processing|Slide processor|slide|sample|control stain intensity|% of control|90 100 110|0.08 0|1800|reagent not delivered|-0.6 0|open_bay load_slide close_bay run_stain get_run_report stop_run unload_slide
culture|Bioreactor or culture system|culture vessel|setting|culture temperature|deg C|30 34 37|0 0.5|900|probe not in the liquid|0 -4|open_vessel inoculate close_vessel control_culture read_culture_temperature stop_control harvest
light_source|Lamp or photoreactor|reference detector|setting|light output|% of maximum|25 50 100|0.05 0|20|lamp aging|-0.35 0|open_shutter_box place_detector close_shutter_box illuminate read_light_output stop_light remove_detector
sensing|Sensor or monitor|reference source|sample|reference temperature|deg C|4 22 37|0 0.5|60|sensor offset|0 3|expose_sensor place_reference settle_sensor log_reading read_sensor stop_log remove_reference
activity_tracking|Activity monitor|inert moving target|sample|distance moved|cm|50 120 300|0.05 0|120|blocked sensor beam|-0.4 0|open_enclosure place_target close_enclosure track get_track_summary stop_tracking remove_target
software|Instrument control software|reference record|identity|record received|id|0 0 0|0 0|5|record never arrives|0 0|open_session queue_record confirm_queue run_export read_record cancel_export clear_record
clinical_analysis|Clinical or blood analyzer|sample tube|sample|control analyte|% of target|90 100 110|0.05 0|180|reagent loss|-0.3 0|open_sampler load_sample prime_analyzer analyze get_result_report stop_analysis unload_sample
airflow|Hood or fan unit|anemometer|setting|air velocity|m/s|0.3 0.4 0.5|0.1 0|60|filter loading|-0.35 0|open_sash place_anemometer close_sash run_fan read_air_velocity stop_fan remove_anemometer
switching|Switched outlet|indicator load|identity|powered load|id|0 0 0|0 0|2|relay does not switch|0 0|switch_off connect_load arm_outlet switch_on read_load_indicator cancel_switch disconnect_load
sonication|Ultrasonicator|tube|setting|delivered energy|J|100 500 2000|0.06 0|120|poor acoustic coupling|-0.35 0|open_chamber load_tube close_chamber sonicate read_delivered_energy stop_sonication unload_tube
positioning|Positioner or magnet stage|plate|setting|stage position|mm|2 5 10|0 0.2|5|missed motor steps|0 -1.5|clear_stage load_plate seat_plate move_to_position read_position stop_motion unload_plate
photometry|Spectrophotometer or fluorometer|cuvette or drop|sample|reference absorbance|AU|0.2 0.5 1|0.03 0.005|10|path length error|-0.5 0|open_arm load_sample close_arm measure get_result cancel_measurement clear_sample
passive|Passive accessory|item|identity|item seen in position|id|0 0 0|0 0|3|item not seated|0 0|clear_position place_item seat_item observe read_observation stop_observation remove_item
""".strip()

# First match on the catalog's device type wins.
RULES = (
    ("passive", r"passive|manual 96-channel|mini gel electrophoresis tank"), ("switching", r"power strip|outlet"),
    ("software", r"software|data system"), ("activity_tracking", r"activity monitor"), ("airflow", r"fan hood|fume hood|safety cabinet"),
    ("water", r"water purif"), ("sonication", r"sonicat"), ("positioning", r"motorized magnet|magnet(ic)? (module|stage|plate)|tilter|z-axis|lift\b"),
    ("plate_processing", r"print-and-apply|print and apply|labeler|seal|peel|decap|capper|screw cap|delid|lid valet|lid handl"),
    ("scanning", r"barcode|code reader|rack reader|2d code"), ("evaporation", r"evaporat|freeze dryer|vacuum concentrator|lyophil|speedvac"),
    ("cryostorage", r"liquid nitrogen|nitrogen vapor|vapor freezer"), ("sectioning", r"microtome|cryostat"),
    ("digital_pcr", r"digital pcr"), ("sequencing", r"sequenc"), ("weighing", r"balance\b|weigh"),
    ("thermal_cycling", r"thermal cycler|thermocycler|pcr"), ("electroporation", r"electropor|blotting|blot transfer|power supply"),
    ("washing", r"wash"), ("moving", r"plate loader|integration workstation"), ("centrifugation", r"centrifug"),
    ("cell_separation", r"cell separator|exosome"), ("slide_processing", r"stainer"), ("binding", r"biosensor|circular dichro|interferometr|plasmon"),
    ("sequencing", r"cytoprofiling"), ("clinical_analysis", r"hematolog|clinical chem"), ("library_prep", r"blood sampler|partition|single-cell capture|library preparation system|droplet microfluid"),
    ("imaging", r"high-content|microscope|imager|imaging|scanner|camera|light.?sheet|screening system|confocal"),
    ("cell_counting", r"cell count|cell viab|viability analy|coulter|fluorescence cell analyzer|image cytometer"),
    ("cytometry", r"cytomet|sorter|bead analyzer|bead-based multiplex|multiplex analyzer"), ("electrochemistry", r"potentiostat|impedance|resistance measure|multielectrode|patch clamp|electrochem(?!ilum)"),
    ("electrophoresis", r"electrophor|capillary western"), ("extraction", r"nucleic acid|spin-column|plasmid pur|magnetic particle proc"),
    ("dissociation", r"dissociat|homogeni|bead mill|bead beater"), ("light_source", r"photoreact|\blamp\b|light source"),
    ("thermal_analysis", r"calorim|thermogravim|melting point"), ("spectrometry", r"diffractom"),
    ("synthesis", r"synthe|(?<!bio)reactor|hydrogenat|formulation|powder|gravimetric|dosing unit|liquid dosing"),
    ("culture", r"bioreactor|cell culture|culture system|colony|cell line develop|t-flask|seeder"),
    ("material_testing", r"rheomet|viscom|density meter|titrat|ph and cond|dissolution|refractom|volume check|volume verif|precipitate check"),
    ("particle_sizing", r"light scatter|particle|mass photom|laser diffraction"),
    ("photometry", r"microvolume|cuvette spectro|fluorometer|uv-vis|diode array"),
    ("chromatography", r"chromatog|hplc|uhplc|\blc\b|lc-ms|sfc|fplc|purification system"), ("spectrometry", r"mass spec|gc-ms|spectromet|nmr|ftir|diffractom|maldi|spe-ms"),
    ("moving", r"\barm\b|rail|plate.handl|autosampler|mobile|conveyor|transport|sample changer|gripper|plate mover|tube handler"),
    ("fluid_control", r"circulator|chiller"), ("pressure_control", r"pump|vacuum|positive pressure|manifold|pressure controller"),
    ("storage", r"store|storage|stacker|hotel|carousel|freezer"), ("incubation", r"no shaker"),
    ("shaking", r"shak|vortex|mixer|stirr"), ("incubation", r"incubat|hypoxia|stability chamber"), ("heating", r"heat|cool|peltier|temperature module|hotplate|thermal block"),
    ("sensing", r"monitoring|temperature and humidity|thermometer|sensor"), ("binding", r"thermal unfolding|stability (analyzer|platform)|nanodsf"),
    ("plate_reading", r"plate reader|reader|fluorometer|spectrophotom|luminomet|nephelom|photometric|metabolic analyzer|immunoassay|proteomics"),
    ("dispensing", r"dispens|acoustic|drop setter|inkjet"), ("pipetting", r"pipet|liquid handl|workstation"),
)
AISLES = {"chemistry_compound_mgmt": "synthesis", "sample_storage": "storage", "liquid_handling": "pipetting", "dispensing_washing": "dispensing",
          "cell_culture_seeding": "culture", "incubation": "incubation", "thermal_shaking": "heating", "plate_logistics": "plate_processing",
          "arms_rails": "moving", "readers": "plate_reading", "imaging": "imaging", "flow_cytometry": "cytometry", "biophysics_other": "binding",
          "genomics": "library_prep", "analytical_lcms": "spectrometry", "invivo_dmpk_physchem": "material_testing", "utilities_sensing": "sensing"}
# Reviewed by hand where the words mislead the rules.
OVERRIDES = json.loads((HERE / "overrides.json").read_text()) if (HERE / "overrides.json").exists() else {}
VERBS = ("open", "load", "close", "start", "read", "stop", "unload")


def classes():
    out = {}
    for line in TABLE.split("\n"):
        key, name, carrier, kind, quantity, unit, values, tolerance, seconds, fault, bias, ops = line.split("|")
        numbers = lambda text: [float(v) for v in text.split()]
        out[key] = dict(name=name, carrier=carrier, kind=kind, quantity=quantity, unit=unit, values=numbers(values),
                        tolerance=numbers(tolerance), seconds=int(seconds), fault=fault, bias=numbers(bias),
                        operations=dict(zip(VERBS, ops.split())))
        if len(out[key]["operations"]) != 7 or len(out[key]["values"]) != 3:
            raise ValueError("incomplete class " + key)
    return out


def assign(entry):
    if entry["id"] in OVERRIDES:
        return OVERRIDES[entry["id"]]
    text = entry["device_type"].lower()
    return next((key for key, pattern in RULES if re.search(pattern, text)), AISLES[entry["category"]])


def main():
    known = classes()
    hall = json.loads(HALL.read_text(encoding="utf-8"))["instruments"]
    rows = [(e["id"], assign(e)) for e in sorted(hall, key=lambda e: e["id"])]
    if {c for _, c in rows} - known.keys() or set(OVERRIDES) - {i for i, _ in rows}:
        raise ValueError("unknown class or override")
    (HERE / "classes.json").write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    with (HERE / "twins.tsv").open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, delimiter="\t", lineterminator="\n").writerows([("hall_id", "class"), *rows])
    print(len(rows), "entries,", len({c for _, c in rows}), "of", len(known), "classes used")


if __name__ == "__main__":
    sys.exit(main())
