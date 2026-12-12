"""Exact-model evidence for single-trace QC tasks. Each URL is a vendor source."""

import re


OPERATIONS = {
    "spr": "Qualify a synthetic reference binding sensorgram against its blank",
    "bli": "Qualify a synthetic reference binding wavelength shift against its blank",
    "itc": "Qualify the pulses in a synthetic reference titration power trace",
    "biomolecular_dsc": "Qualify the peak in a synthetic single-transition reference thermogram",
    "nanodsf": "Qualify a synthetic two-wavelength reference unfolding trace",
}

CYTIVA = "https://cdn.cytivalifesciences.com/api/public/content/digi-32607-original#page=4"
INSIGHT = "https://d3.cytivalifesciences.com/prod/IFU/29751155.pdf"
CARTERRA = "https://carterra-bio.com/product-overview/"
OCTET = "https://www.sartorius.com/en/products/biolayer-interferometry/octet-n1"
BIACORE_EVALUATION = "https://d3.cytivalifesciences.com/prod/IFU/29287248.pdf#page=13"
PANTA = "https://nanotempertech.com/prometheus-panta/"
OCTET_API = "https://www.sartorius.com/download/552468/octet-software-version-10-datasheet-en-sartorius-data.pdf#page=7"
GATOR = "https://www.gatorbio.com/instruments/"
PIVOT = "https://www.gatorbio.com/instruments/gator-pivot/"
PEAQ_ITC = "https://www.malvernpanalytical.com/en/support/product-support/microcal-range/microcal-itc-range/microcal-peaq-itc-automated"
PEAQ_DSC = "https://www.malvernpanalytical.com/en/products/technology/microcalorimetry/differential-scanning-calorimetry"
LEGACY_MICROCAL = "https://www.malvernpanalytical.com/en/learn/knowledge-center/user-manuals/man0557en"
TA = "https://www.tainstruments.com/products/microcalorimetry/"
PROMETHEUS = "https://support.nanotempertech.com/hc/en-us/articles/17986245517073-Prometheus-Series-NT-48-and-NT-Plex-user-manual"
TYCHO = "https://support.nanotempertech.com/hc/en-us/articles/18028393126545-Publishing-Tycho-NT-6-data"


def profile(maker, model, family, source, read_positions=1, *, api=None, hall_id=None):
    """read_positions is the number of modeled addresses, never a throughput rating."""
    slug = re.sub(r"[^a-z0-9]+", "-", f"{maker}-{model}".lower().replace("+", "-plus")).strip("-")
    api_kind, api_url, scope = api or ("unverified", "", "Exact-model programmatic interface unverified.")
    return {
        "id": slug,
        "manufacturer": maker,
        "model": model,
        "family": family,
        "operation": OPERATIONS[family],
        "source_url": source,
        "api_status": "documented" if api else "unverified",
        "api_kind": api_kind,
        "api_url": api_url,
        "api_scope": scope,
        "read_positions": read_positions,
        **({"hall_id": hall_id} if hall_id else {}),
    }


# The Cytiva selection guide lists each named system with compatible software
# and options. The API guide documents the licensed, read-only route.
INSIGHT_API = ("data_export", INSIGHT, "Licensed Biacore Insight Data Integration extension for export of stored runs and evaluations.")
OCTET_AUTOMATION = ("instrument_control", OCTET_API, "Octet software automation interface over RS-232 or TCP/IP for automated acquisition and analysis.")
PIVOT_API = ("instrument_control", PIVOT, "Vendor identifies an instrument API for robotic integration. Individual commands are unverified.")


PROFILES = [
    profile("Cytiva", "Biacore X100", "spr", CYTIVA),
    profile("Cytiva", "Biacore 1K", "spr", CYTIVA, api=INSIGHT_API),
    profile("Cytiva", "Biacore 1K+", "spr", CYTIVA, api=INSIGHT_API),
    profile("Cytiva", "Biacore 8S", "spr", CYTIVA, 8, api=INSIGHT_API),
    profile("Cytiva", "Biacore 8S+", "spr", CYTIVA, 8, api=INSIGHT_API),
    # SPR addresses below are independent analyte channels, not array spots.
    profile("Carterra", "LSA-XT", "spr", CARTERRA),
    profile("Carterra", "Ultra", "spr", CARTERRA),
    profile("Carterra", "Vega", "spr", CARTERRA, 48),
    profile("Sartorius", "Octet N1", "bli", OCTET),
    profile("Sartorius", "Octet R2", "bli", OCTET, 2),
    profile("Sartorius", "Octet R4", "bli", OCTET, 4),
    profile("Sartorius", "Octet R8", "bli", OCTET, 8),
    profile("Sartorius", "Octet R8e", "bli", OCTET, 8),
    profile("Sartorius", "Octet RH16", "bli", OCTET, 16, api=OCTET_AUTOMATION),
    profile("Gator Bio", "Gator Pilot", "bli", GATOR, 4),
    profile("Gator Bio", "Gator Prime", "bli", GATOR, 8),
    profile("Gator Bio", "Gator Plus", "bli", GATOR, 8),
    profile("Gator Bio", "Gator Plus+", "bli", GATOR, 8),
    profile("Gator Bio", "Gator Pivot", "bli", GATOR, 16, api=PIVOT_API),
    profile("Malvern Panalytical", "MicroCal PEAQ-ITC", "itc", PEAQ_ITC),
    profile("Malvern Panalytical", "MicroCal PEAQ-ITC Automated", "itc", PEAQ_ITC),
    profile("Malvern Panalytical", "MicroCal VP-ITC", "itc", LEGACY_MICROCAL),
    profile("Malvern Panalytical", "MicroCal iTC200", "itc", LEGACY_MICROCAL),
    profile("Malvern Panalytical", "MicroCal Auto-iTC200", "itc", LEGACY_MICROCAL),
    profile("Malvern Panalytical", "MicroCal PEAQ-DSC", "biomolecular_dsc", PEAQ_DSC),
    profile("Malvern Panalytical", "MicroCal PEAQ-DSC Automated", "biomolecular_dsc", PEAQ_DSC),
    profile("Malvern Panalytical", "MicroCal VP-Capillary DSC", "biomolecular_dsc", LEGACY_MICROCAL),
    profile("Malvern Panalytical", "MicroCal VP-DSC", "biomolecular_dsc", LEGACY_MICROCAL),
    profile("TA Instruments", "Affinity ITC", "itc", TA),
    profile("TA Instruments", "Nano ITC", "itc", TA),
    profile("TA Instruments", "Nano DSC", "biomolecular_dsc", TA),
    profile("TA Instruments", "Rapid Screening DSC", "biomolecular_dsc", TA),
    profile("NanoTemper Technologies", "Prometheus NT.48", "nanodsf", PROMETHEUS),
    profile("NanoTemper Technologies", "Prometheus NT.Plex", "nanodsf", PROMETHEUS),
    profile("NanoTemper Technologies", "Tycho NT.6", "nanodsf", TYCHO),
]

# Existing hall IDs may differ from model slugs, particularly for plus variants.
PROFILES.extend([
    profile("Cytiva", "Biacore 1S+", "spr", CYTIVA, api=INSIGHT_API,
            hall_id="cytiva-biacore-1s"),
    profile("Cytiva", "Biacore 8K+", "spr", BIACORE_EVALUATION, 8, api=INSIGHT_API,
            hall_id="cytiva-biacore-8k"),
    profile("Cytiva", "Biacore T200", "spr", BIACORE_EVALUATION, hall_id="cytiva-biacore-t200"),
    profile("Carterra", "LSA", "spr", CARTERRA, hall_id="carterra-lsa"),
    profile("Sartorius", "Octet RH96", "bli",
            "https://www.sartorius.com/en/products/biolayer-interferometry/octet-automation",
            96, api=OCTET_AUTOMATION, hall_id="sartorius-octet-rh96"),
    profile("Gator Bio", "Gator Pro", "bli", GATOR, 32, hall_id="gator-bio-gator-pro"),
    profile("NanoTemper Technologies", "Prometheus Panta", "nanodsf", PANTA,
            api=("instrument_control", PANTA, "Vendor describes APIs for integration into an automation workflow. Commands are unverified."),
            hall_id="nanotemper-technologies-prometheus-panta"),
])

for p in PROFILES:
    if p["api_kind"] == "data_export":
        p["local_adapter"] = "expansion.biophysics.insight.read_run_response"
        p["local_adapter_scope"] = "Fetch a stored run response over HTTPS with the site's licensed request DTO. Tested against a mock server connection."
