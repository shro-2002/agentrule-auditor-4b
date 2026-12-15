"""Guard for every paid call: needs a free estimate, an owner-approved line and must keep the reserve."""

import json
import time
from pathlib import Path


class LedgerRefusal(RuntimeError):
    pass


class Ledger:
    def __init__(self, path, balance, reserve, approved):
        self.path, self.balance, self.reserve, self.approved = Path(path), balance, reserve, approved

    def authorise(self, item, estimate):
        if estimate is None:
            raise LedgerRefusal(f"{item}: no estimate=True result")
        if item not in self.approved:
            raise LedgerRefusal(f"{item}: no owner-approved budget line")
        if estimate > self.approved[item]:
            raise LedgerRefusal(f"{item}: estimate {estimate} over approved {self.approved[item]}")
        if self.balance - estimate < self.reserve:
            raise LedgerRefusal(f"{item}: would leave {self.balance - estimate}, below reserve {self.reserve}")
        self.balance -= estimate
        with self.path.open("a") as f:
            f.write(json.dumps({"ts": time.time(), "item": item, "estimate": estimate, "balance_after": self.balance}) + "\n")
