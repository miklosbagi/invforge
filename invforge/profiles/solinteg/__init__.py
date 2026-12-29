from invforge.core.profile import Profile


def _load_firmwares() -> dict[str, Profile]:
    from .firmwares import V10_04_V12_12

    return {p.firmware: p for p in [V10_04_V12_12.PROFILE]}


FIRMWARES: dict[str, Profile] = _load_firmwares()
