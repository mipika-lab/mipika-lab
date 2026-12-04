import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from build_analysis import saved_exhibition_ranks, saved_equipment, data_rating

DAY=dt.date(2026,12,3)

class SavedExhibitionTest(unittest.TestCase):
    def test_all_venues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            dest=root/"20261203"
            dest.mkdir()
            for v in range(1,25):
                entries=[dict(lane=i,registration=str(4000+i),motor_number=i,exhibition_time=6.7+i/100,lap_time=36+i/10,straight_time=6.5+i/100,turn_time=None) for i in range(1,7)]
                race=dict(venue=v,race=1,entries=entries)
                snapshot=dict(schema_version=1,date=DAY.isoformat(),venue=v,race=1,source="official_pre_race",observed_at="2026-12-03T12:00:00+09:00",entries=entries)
                p=dest/f"{v:02}-01.json"
                p.write_text(json.dumps(snapshot))
                ranks=saved_exhibition_ranks(DAY,race,root)
                self.assertEqual(set(ranks),{"exhibition_time","lap_time","straight_time"})
                self.assertEqual(ranks["lap_time"][1],1)
                self.assertEqual(ranks["straight_time"][6],6)
                snapshot["entries"][0]["lap_time"]=None
                p.write_text(json.dumps(snapshot))
                self.assertNotIn("lap_time",saved_exhibition_ranks(DAY,race,root))
                bad=dict(race,entries=[dict(e) for e in entries])
                bad["entries"][0]["motor_number"]=99
                self.assertEqual(saved_exhibition_ranks(DAY,bad,root),{})
    def test_equipment_all_venues_without_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"exhibition"
            dest=root.parent/"exhibition-equipment"/"20261203"
            dest.mkdir(parents=True)
            for v in range(1,25):
                entries=[dict(lane=i,registration=str(4000+i),motor_number=i,parts_replaced="リング×2" if i==4 else "",new_propeller=i==3) for i in range(1,7)]
                race=dict(venue=v,race=1,entries=entries)
                snapshot=dict(schema_version=1,date=DAY.isoformat(),venue=v,race=1,source="official_pre_race",observed_at="2026-12-03T12:00:00+09:00",entries=entries)
                p=dest/f"{v:02}-01.json"
                p.write_text(json.dumps(snapshot))
                self.assertEqual(saved_exhibition_ranks(DAY,race,root),{})
                equipment=saved_equipment(DAY,race,root)
                self.assertEqual(equipment[4]["parts_replaced"],"リング×2")
                self.assertTrue(equipment[3]["new_propeller"])
                self.assertFalse(equipment[1]["new_propeller"])
                bad=dict(race,entries=[dict(e) for e in entries])
                bad["entries"][0]["motor_number"]=99
                self.assertEqual(saved_equipment(DAY,bad,root),{})
    def test_insufficient_samples_reported(self):
        stats=dict(classified=2,exhibition_samples=2,top2=50,average_exhibition_rank=3)
        rating=data_rating(stats,stats,dict(samples=2,mean_top2_residual=0),[{"_lap_time_rank":1},{"_straight_time_rank":2}])
        self.assertIsNone(rating["overall"])
        self.assertEqual(rating["lap_time_samples"],1)
        self.assertEqual(rating["straight_time_samples"],1)

if __name__=="__main__":
    unittest.main()
