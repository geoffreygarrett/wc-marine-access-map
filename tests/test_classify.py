from marine_zones.classify import classify_access_class


def test_restricted_classification():
    access_class, confidence, _ = classify_access_class("No take sanctuary zone - restricted")
    assert access_class == "restricted_no_take"
    assert confidence == "high"


def test_controlled_classification():
    access_class, _, _ = classify_access_class("Controlled area, permit required for shore angling")
    assert access_class == "controlled_permit_required"


def test_unknown_classification():
    access_class, confidence, _ = classify_access_class("Unclear wording with no legal text")
    assert access_class == "unknown_verify"
    assert confidence == "low"
