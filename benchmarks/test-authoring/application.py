"""Synthetic implementation supplied to the test authoring exercise."""


def validate_application(applicant_id: str, category: str, remarks: str) -> dict:
    missing = []
    if applicant_id == "":
        missing.append("applicant_id")
    if category == "":
        missing.append("category")
    if missing:
        return {"code": "E-001", "fields": missing}
    if category not in {"A", "B"}:
        return {"code": "E-002"}
    if len(remarks) > 100:
        return {"code": "E-003"}
    return {"code": "OK", "applicant_id": applicant_id}
