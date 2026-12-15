import json

import pytest

from ledger import Ledger, LedgerRefusal


def test_refuses_unestimated_and_reserve_breach_and_logs(tmp_path):
    path = tmp_path / "ledger.jsonl"
    led = Ledger(path, balance=1250, reserve=250, approved={"invent-1000": 100})
    with pytest.raises(LedgerRefusal, match="estimate"):
        led.authorise("invent-1000", estimate=None)
    with pytest.raises(LedgerRefusal, match="approved"):
        led.authorise("unknown-item", estimate=10)
    with pytest.raises(LedgerRefusal, match="over"):
        led.authorise("invent-1000", estimate=150)
    led.authorise("invent-1000", estimate=100)
    assert json.loads(path.read_text().splitlines()[-1])["item"] == "invent-1000"
    big = Ledger(path, balance=300, reserve=250, approved={"run": 100})
    with pytest.raises(LedgerRefusal, match="reserve"):
        big.authorise("run", estimate=100)
