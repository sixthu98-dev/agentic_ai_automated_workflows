import pytest
from src.aras_runtime.connectivity import validate_connectivity_report

def report():
    return {"l1":{"status":"NOT_PROBED"},"l2":{"status":"NOT_PROBED"},
            "l3":{"status":"VERIFIED","checks":["dns"]},
            "l4":{"status":"VERIFIED","checks":["tcp"]},"l5":{"status":"VERIFIED"},
            "l6":{"status":"VERIFIED"},"l7":{"status":"VERIFIED","checks":["protocol"]}}

def test_honest_report_is_accepted():
    assert validate_connectivity_report(report())["l1"]["status"] == "NOT_PROBED"

@pytest.mark.parametrize("layer", ["l1", "l2"])
def test_l1_l2_cannot_be_claimed_verified(layer):
    value = report()
    value[layer] = {"status":"VERIFIED"}
    with pytest.raises(ValueError):
        validate_connectivity_report(value)

def test_missing_layer_is_rejected():
    value = report()
    value.pop("l2")
    with pytest.raises(ValueError):
        validate_connectivity_report(value)
