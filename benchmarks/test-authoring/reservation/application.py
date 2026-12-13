"""Synthetic state changes supplied to the reservation test exercise."""


def apply_reservation(holds: dict[str, int], command: dict) -> dict:
    action = command["action"]
    key = command["key"]
    if action == "cancel":
        if key not in holds:
            return {"code": "E-NOT-FOUND"}
        del holds[key]
        return {"code": "OK"}

    units = command["units"]
    if units < 1:
        return {"code": "E-INPUT"}
    if key in holds:
        if holds[key] == units:
            return {"code": "OK"}
        return {"code": "E-CONFLICT"}
    if sum(holds.values()) + units > 3:
        return {"code": "E-FULL"}
    holds[key] = units
    return {"code": "OK"}
