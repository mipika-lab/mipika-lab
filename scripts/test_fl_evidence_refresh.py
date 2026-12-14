import json
import tempfile
import unittest
from pathlib import Path
from collect_start_penalties import load_evidence
from start_penalty_evidence import pending_counts

class EvidenceRefreshTest(unittest.TestCase):
    def test_normal_refresh_reads_verified_carryover_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            day="2026-11-01"
            row=dict(complete=True,verified_as_of=day,incidents=[
                dict(id="old",kind="F",source_url="https://example.org/old",status="pending")])
            (root/"fl-ledger.json").write_text(json.dumps(dict(entries={"1234":row})))
            assert pending_counts("1234",day,load_evidence(day,root))=={"F":1,"L":0}
            assert pending_counts("1234","2026-11-02",load_evidence("2026-11-02",root))=={"F":None,"L":None}
            dated=root/"start-penalty-evidence"
            dated.mkdir()
            (dated/"20261101.json").write_text(json.dumps(dict(date=day,entries={"1234":dict(complete=True,as_of=day,incidents=[])})))
            assert pending_counts("1234",day,load_evidence(day,root))=={"F":0,"L":0}

if __name__=="__main__":
    unittest.main()
