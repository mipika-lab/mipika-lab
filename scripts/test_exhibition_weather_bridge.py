import unittest
import tempfile
import datetime as dt
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
import collect_race_conditions as c

class BridgeTest(unittest.TestCase):
    def test_publish_matching_snapshot(self):
        now=dt.datetime(2026,12,2,12,0,tzinfo=c.JST)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"data/programs/20261202/06-01.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps(dict(schema_version=1,date="2026-12-02",venue=6,race=1,entries=[])))
            real_path=Path
            response=MagicMock()
            response.geturl.return_value="https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd=20261202&jcd=06&rno=1"
            response.read.return_value=b"<html></html>"
            clock=MagicMock()
            clock.now.return_value=now
            clock.fromisoformat.side_effect=dt.datetime.fromisoformat
            with patch.object(c,"Path",side_effect=lambda x:root/real_path(x)),patch.object(c.dt,"datetime",clock),patch.object(c,"urlopen") as op,patch.object(c,"verify_race_identity"),patch.object(c,"parse",return_value=[dict(lane=i,registration=str(5000+i),motor_number=i,exhibition_time=6.70+i/100) for i in range(1,7)]),patch.object(c,"parse_start_order",return_value=dict(status="unverified")),patch.object(c,"parse_weather",return_value=None),patch.object(c.time,"sleep"):
                op.return_value.__enter__.return_value=response
                c.collect(dict(venue=6,race=1,status="scheduled",deadline="12:10"),"2026-12-02")
                dest=root/"data/exhibition/20261202/06-01.json"
                self.assertTrue(dest.exists())
                self.assertEqual(json.loads(dest.read_text())["race"],1)
                dest.unlink()
                c.collect(dict(venue=6,race=1,status="scheduled",deadline="11:59"),"2026-12-02")
                self.assertFalse(dest.exists())
if __name__=="__main__":unittest.main()
