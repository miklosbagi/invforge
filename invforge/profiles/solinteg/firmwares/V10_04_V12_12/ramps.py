"""Parametric ramp-scenario data builder for firmware V10_04_V12_12 (see
invforge/core/generator.py). Returns the same static:/timeseries: shape
a hand-written scenario YAML parses into.

Same constant-power model as the Sigenergy profile's ramps: power is
derived from capacity and the SoC delta over the requested duration,
linearly interpolated from that value down to 0 across the two samples.

Sign convention, confirmed on the real device (battery_mode=1 "charge"
alongside battery_power=-0.297 kW and battery_current=-0.4 A): negative
battery power/current means charging, positive means discharging.
"""

from __future__ import annotations

from invforge.core.ramp_params import RampParams

# Assumed, not read from the device: neither the Solinteg table nor the
# SunSpec nameplate (model 120 WHRtg=0, AhrRtg unimplemented) reports the
# real installation's battery capacity. Only scales the synthetic power.
_ASSUMED_CAPACITY_KWH = 10.24
_BATTERY_VOLTAGE_V = 451.5  # recorded fixture's battery_voltage
_BATTERY_MODE_DISCHARGE, _BATTERY_MODE_CHARGE = 0, 1


def build_ramp_scenario_data(params: RampParams) -> dict[str, object]:
    energy_kwh = _ASSUMED_CAPACITY_KWH * abs(params.start_pct - params.end_pct) / 100.0
    power_kw = energy_kwh / (params.duration_s / 3600.0)
    draining = params.direction == "drain"
    power_w = round(power_kw * 1000) * (1 if draining else -1)
    current_raw = round(power_w / _BATTERY_VOLTAGE_V * 10)  # gain 10

    return {
        "static": {
            "unit_255": {
                10000: "SYNTH-GEN-0001",  # device_sn
                10008: 0x1E04,  # inverter_model: type 30 / model 4 = MHT-10K-25
                10105: 2,  # inverter_working_status: on-grid
                30254: round(_BATTERY_VOLTAGE_V * 10),  # battery_voltage
                33001: 10000,  # battery_soh (gain 100 -> 100.00%)
                40004: "SOLINTEG",  # sunspec_m1_mn
                40052: "SYNTH-GEN-0001",  # sunspec_m1_sn
            },
        },
        "timeseries": [
            {
                "t": 0,
                33000: round(params.start_pct * 100),  # battery_soc (gain 100)
                30256: _BATTERY_MODE_DISCHARGE if draining else _BATTERY_MODE_CHARGE,
                30258: power_w,  # battery_power (S32, gain 1000 -> kW)
                30255: current_raw,  # battery_current (S16, gain 10)
            },
            {
                "t": params.duration_s,
                33000: round(params.end_pct * 100),
                30258: 0,
                30255: 0,
            },
        ],
    }
