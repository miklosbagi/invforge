from pathlib import Path

from invforge.core.profile import Profile

from .ramps import build_ramp_scenario_data
from .registers import DEFAULT_UNIT, READ_ANCHORS, REGISTERS

FIRMWARE = "V10_04_V12_12"

# The real device accepts only READ_ANCHORS as a read's starting address
# (see registers.py), so every other address across the map's span is a
# non-anchor. Derived here rather than listed, since it's ~60k addresses.
_SPAN = range(min(r.address for r in REGISTERS), max(r.address + r.count for r in REGISTERS))
NON_ANCHOR_ADDRESSES = frozenset(_SPAN) - READ_ANCHORS

PROFILE = Profile(
    name="solinteg",
    firmware=FIRMWARE,
    registers=REGISTERS,
    default_unit=DEFAULT_UNIT,
    scenarios_dir=Path(__file__).parent / "scenarios",
    ramp_builder=build_ramp_scenario_data,
    non_anchor_addresses=NON_ANCHOR_ADDRESSES,
    fill_value=0xFFFF,  # unmapped words read as 0xFFFF on the real device
)
