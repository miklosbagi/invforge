"""Solinteg MHT hybrid inverter register map, unit 255, holding registers
(FC3) only. Mapped against a real MHT-10K-25 (model word 0x1E04)
through a DuoCom Wi-Fi/LAN stick over LAN, firmware bytes
0A 04 00 00 / 0C 0C 05 00 at 10011-10014 (hence this directory's name).
The recorded fixture's identifiers are fakes substituted after capture:
the serial (2001, 10000, 40052) keeps the real format but not the real
unit digits, and the stick's IP (10016), MAC (10026) and Wi-Fi SSID
(20100) are placeholders. Every address the device serves is in `register_map.csv`, not a
driver-relevant subset as with Sigenergy, so a client can be tested
against the complete map:

- `solinteg-v00.03`: named per Solinteg's "Hybrid Inverter Modbus
  Register Table" V00.03 (2023-06-26), with type and gain as documented.
- `sunspec-model-<n>`: the device also exposes a SunSpec map at
  40000-40325 (models 1, 103, 120, 121, 123, 124, 160 with 4 MPPT
  modules); named per the SunSpec model definitions.
- `observed`: undocumented addresses found by a read-only sweep of the
  whole 0-65535 space, named `reg_<address>`. A 2-word S32 where the
  read-start pattern implies one, otherwise per-word U16 (S16 when the
  capture showed it going negative). Gains are unknown, so 1.

`read_anchors.txt` lists the only addresses the device accepts as the
STARTING address of a read. Everywhere else in the map a solo read fails
with exception 2, but a range read that starts on an anchor covers it
fine. That includes interior words of 32-bit and string fields and the
gaps between fields: 10001 fails while 10000 x8 returns the serial.
Words no field covers read as 0xFFFF inside a range read, reproduced via
`Profile.fill_value` (see `__init__.py`).

Confirmed on the real device but NOT reproduced by the simulator:

- Reading 4000 makes the inverter report device_sn (10000-10007) and
  10057-10058 as zeros to every client for as long as the connection
  that read it stays open. The 4000-4019 block is left out of the map
  and was never read during the recorded capture.
- FC4, and any unit id other than 255, gets no response at all, not an
  exception. The simulator answers FC4 with zeros and an unknown unit
  id with exception 11 (gateway target failed to respond).
- A read of 1000 x120, which runs from the 1000 block across the
  1033-1099 gap, returns a malformed frame.
- The device accepts count=126, one over the Modbus limit of 125.
- The DuoCom stick accepts at most two Modbus TCP connections at once;
  a third is refused at TCP level.
"""

from __future__ import annotations

import csv
from pathlib import Path

from invforge.core.registers import DType, RegisterDef

UNIT = 255
DEFAULT_UNIT = UNIT

_HERE = Path(__file__).parent


def _load_registers(path: Path) -> list[RegisterDef]:
    with path.open(newline="") as fh:
        return [
            RegisterDef(
                address=int(row["address"]),
                name=row["name"],
                count=int(row["count"]),
                dtype=DType(row["dtype"]),
                unit=UNIT,
                gain=float(row["gain"]),
                dynamic=row["dynamic"] == "1",
            )
            for row in csv.DictReader(fh)
        ]


def _load_anchors(path: Path) -> frozenset[int]:
    anchors: set[int] = set()
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        lo, _, hi = line.partition("-")
        anchors.update(range(int(lo), int(hi or lo) + 1))
    return frozenset(anchors)


REGISTERS: list[RegisterDef] = _load_registers(_HERE / "register_map.csv")
READ_ANCHORS: frozenset[int] = _load_anchors(_HERE / "read_anchors.txt")
