"""Engine-level smoke tests for the Solinteg profile -- exercises the
vendor-agnostic core (profile/scenario/server) against the real capture,
without opening a network socket."""

from __future__ import annotations

from invforge import profiles
from invforge.core import server as sim_server
from invforge.core.generator import resolve_generated
from invforge.core.registers import decode_numeric
from invforge.core.scenario import Scenario
from invforge.profiles.solinteg.firmwares.V10_04_V12_12 import PROFILE
from invforge.profiles.solinteg.firmwares.V10_04_V12_12.registers import READ_ANCHORS

UNIT = 255
RECORDED = "2026-12-29-afternoon-grid-tied-charging"


def _load(name: str) -> Scenario:
    sub = "recorded" if name.startswith("202") else "synthetic"
    return Scenario.from_yaml(PROFILE.scenarios_dir / sub / f"{name}.yaml", PROFILE)


def _blocks_for(scenario: Scenario) -> dict[int, sim_server.IllegalAwareBlock]:
    blocks = sim_server.build_blocks(PROFILE)
    sim_server.apply_exceptions(blocks, scenario)
    sim_server.write_scenario_statics(blocks, PROFILE, scenario)
    return blocks


def _decode(blocks: dict[int, sim_server.IllegalAwareBlock], name: str) -> float:
    reg = PROFILE.find_by_name(name)
    assert reg is not None, name
    return decode_numeric(reg, blocks[UNIT].getValues(reg.address, reg.count))


def _text(blocks: dict[int, sim_server.IllegalAwareBlock], name: str) -> str:
    reg = PROFILE.find_by_name(name)
    assert reg is not None, name
    raw = b"".join(w.to_bytes(2, "big") for w in blocks[UNIT].getValues(reg.address, reg.count))
    return raw.rstrip(b"\x00").decode("ascii")


def test_registry_resolves_solinteg():
    assert profiles.get("solinteg", "V10_04_V12_12") is PROFILE
    assert profiles.default_firmware("solinteg") == "V10_04_V12_12"
    assert PROFILE.units == [UNIT]


def test_all_fixtures_load():
    for sub in ("recorded", "synthetic"):
        paths = sorted((PROFILE.scenarios_dir / sub).glob("*.yaml"))
        assert paths, sub
        for path in paths:
            Scenario.from_yaml(path, PROFILE)  # must not raise


def test_recorded_capture_decodes_identity_and_battery():
    blocks = _blocks_for(_load(RECORDED))
    assert _text(blocks, "device_sn") == "A112501190000001"
    assert _text(blocks, "sunspec_m1_mn") == "SOLINTEG"
    assert _decode(blocks, "inverter_model") == 0x1E04  # type 30 / model 4 = MHT-10K-25
    assert _decode(blocks, "battery_soc") == 26.0
    # Real device: charging shows as battery_mode 1 with NEGATIVE power.
    assert _decode(blocks, "battery_mode") == 1
    assert _decode(blocks, "battery_power") < 0


def test_every_captured_anchor_belongs_to_a_register():
    covered = {r.address + k for r in PROFILE.registers for k in range(r.count)}
    assert READ_ANCHORS.issubset(covered)


def test_read_must_start_on_an_anchor_but_may_span_anything():
    """Real device: 10001 alone fails (exception 2), 10000 x8 returns the
    serial, and a range read from an anchor runs straight across
    non-anchors and unmapped gaps."""
    blocks = _blocks_for(_load(RECORDED))
    block = blocks[UNIT]
    assert block.validate(10000, 8) is True
    assert block.validate(10001, 1) is False
    assert block.validate(10000, 21) is True  # crosses 10017-10020 non-anchors
    assert block.validate(11017, 1) is False  # low word of p_ac (S32)
    assert block.validate(11016, 2) is True
    # SunSpec area: most interior words ARE anchors, a few are not.
    assert block.validate(40094, 1) is True
    assert block.validate(40095, 1) is False
    # The 4000 block is deliberately unmapped (reading it has side effects
    # on the real device), so it can't start a read in the simulator.
    assert block.validate(4000, 1) is False


def test_unmapped_words_read_as_0xffff():
    blocks = _blocks_for(_load(RECORDED))
    assert PROFILE.find(UNIT, 1050) is None
    assert blocks[UNIT].getValues(1050, 1) == [0xFFFF]


def test_ramp_generator_uses_solinteg_sign_convention():
    scenario = resolve_generated("linear-drain-100-to-50-60s", PROFILE)
    assert scenario is not None
    assert scenario.value_at(UNIT, 33000, 0.0) == 10000
    assert scenario.value_at(UNIT, 33000, 60.0) == 5000
    assert scenario.value_at(UNIT, 30256, 0.0) == 0  # discharge
    power = scenario.value_at(UNIT, 30258, 0.0)
    assert isinstance(power, int) and power > 0  # discharging is positive


def test_ramp_scenario_interpolates_soc_down():
    scenario = _load("ramp-discharge-100-to-0")
    assert scenario.value_at(UNIT, 33000, 0.0) == 10000
    mid = scenario.value_at(UNIT, 33000, 30.0)
    assert isinstance(mid, int) and 0 < mid < 10000
    assert scenario.value_at(UNIT, 33000, 60.0) == 0


def test_recorded_playback_never_produces_an_invalid_packed_clock():
    """rtc_minute_second packs minute (high byte) and second (low byte);
    linear interpolation between samples would produce second=60+, so the
    clock words must not be ticked."""
    scenario = _load(RECORDED)
    reg = PROFILE.find_by_name("rtc_minute_second")
    assert reg is not None and not reg.dynamic
    for tenth in range(int(scenario.duration() * 10)):
        value = scenario.value_at(UNIT, reg.address, tenth / 10)
        assert isinstance(value, int)
        assert value >> 8 <= 59 and value & 0xFF <= 59, value
