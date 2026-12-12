"""Offline integration fixture: synthetic HTML, not a captured official page."""
import unittest
import re
from collect_exhibition import parse, parse_start_order, verify_race_identity

class ExhibitionTest(unittest.TestCase):
    def setUp(self):
        self.program={"entries":[dict(lane=i,registration=str(5000+i),motor_number=20+i) for i in range(1,7)]}
        rows="".join(f'<tr><td>{i}</td><td></td><td><a href="?toban={5000+i}">選手</a></td><td></td><td>6.8{i}</td><td></td></tr>' for i in range(1,7))
        start="".join(f'<tr><td><span class="table1_boatImage1Number">{i}</span></td></tr>' for i in [1,6,2,3,4,5])
        self.html=f'<table><thead><tr><th>ボートレーサー</th><th>展示タイム</th></tr></thead><tbody>{rows}</tbody></table><table><thead><tr><th>進入</th><th>ST</th></tr></thead><tbody>{start}</tbody></table>'
    def test_identity_and_times(self):
        rows=parse(self.html,self.program)
        self.assertEqual(len(rows),6)
        for row in rows:
            i=row["lane"]
            self.assertEqual(row["registration"],str(5000+i))
            self.assertEqual(row["motor_number"],20+i)
            self.assertAlmostEqual(row["exhibition_time"],6.8+i/100)
    def test_equipment(self):
        html=self.html.replace("<th>ボートレーサー</th><th>展示タイム</th>", "<th>枠</th><th>写真</th><th>ボートレーサー</th><th>体重</th><th>展示タイム</th><th>チルト</th><th>プロペラ</th><th>部品交換</th>")
        for i in range(1,7):
            html=html.replace(f"<td>6.8{i}</td><td></td></tr>", f"<td>6.8{i}</td><td></td><td>{'新' if i==1 else ''}</td><td>{'ピストン×２' if i==1 else ''}</td></tr>")
        rows=parse(html,self.program)
        self.assertTrue(rows[0]["new_propeller"])
        self.assertEqual(rows[0]["parts_replaced"],"ピストン×2")
        self.assertFalse(rows[1]["new_propeller"])
        self.assertEqual(rows[1]["parts_replaced"],"")
        self.assertIsNone(parse(self.html,self.program)[0]["parts_replaced"])
        self.assertIsNone(parse(html.replace("6.81","—"),self.program,allow_partial=True)[0]["new_propeller"])
        early=re.sub(r"6\.8[1-6]","—",html)
        rows=parse(early,self.program,equipment_only=True)
        self.assertTrue(all(x["exhibition_time"] is None for x in rows))
        self.assertEqual(rows[0]["parts_replaced"],"ピストン×2")
        self.assertTrue(rows[0]["new_propeller"])

    def test_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            parse(self.html.replace("toban=5001","toban=9999"),self.program)
    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):
            parse(self.html.replace("6.81","—"),self.program)
    def test_partial_opt_in(self):
        rows=parse(self.html.replace("6.81","—"),self.program,allow_partial=True)
        self.assertEqual(len(rows),6)
        self.assertIsNone(rows[0]["exhibition_time"])
        self.assertEqual(sum(r["exhibition_time"] is not None for r in rows),5)
    def test_partial_all_missing_rejected(self):
        html=self.html
        for i in range(1,7):html=html.replace(f"6.8{i}","—")
        with self.assertRaises(ValueError):parse(html,self.program,allow_partial=True)
    def test_partial_identity_still_required(self):
        with self.assertRaises(ValueError):
            parse(self.html.replace("6.81","—").replace("toban=5001","toban=9999"),self.program,allow_partial=True)
    def test_entry_order_only(self):
        self.assertEqual(parse_start_order(self.html),dict(status="order_only",order=[1,6,2,3,4,5],slow_count=None))
    def test_start_times(self):
        html=self.html.replace('</span></td></tr>','</span></td><td>.12</td></tr>').replace('>6</span></td><td>.12','>6</span></td><td>F.03')
        result=parse_start_order(html)
        self.assertEqual(result["st_by_lane"],{str(i):"F.03" if i==6 else ".12" for i in range(1,7)})
    def test_partial_order_preserves_st_without_declaring_withdrawal(self):
        html=self.html.replace('</span></td></tr>','</span></td><td>.12</td></tr>')
        html=re.sub(r'<tr><td><span class="table1_boatImage1Number">5</span></td><td>\.12</td></tr>','',html)
        self.assertEqual(parse_start_order(html)["status"],"unverified")
        result=parse_start_order(html,allow_partial=True)
        self.assertEqual(result["status"],"partial_order")
        self.assertEqual(result["order"],[1,6,2,3,4])
        self.assertEqual(result["missing_lanes"],[5])
        self.assertEqual(result["st_by_lane"],{str(i):".12" for i in (1,2,3,4,6)})
        self.assertNotIn("withdrawn_lanes",result)

    def test_partial_duplicate_lane_rejected(self):
        html=self.html.replace('>6</span>','>1</span>')
        self.assertEqual(parse_start_order(html,allow_partial=True)["status"],"unverified")

    def test_official_withdrawal_matrix_all_venues(self):
        from itertools import permutations
        from official_zero_odds_v2 import confirmed_withdrawals
        for venue in range(1,25):
            for lane in range(1,7):
                with self.subTest(venue=venue,lane=lane):
                    values={"-".join(p):"欠場" if str(lane) in p else "12.3"
                            for p in permutations("123456",3)}
                    self.assertEqual(confirmed_withdrawals(values),[lane])
                    self.assertEqual(confirmed_withdrawals(dict.fromkeys(values,"0.0")),[])
                    self.assertEqual(confirmed_withdrawals(dict.fromkeys(values,"")),[])
                    incomplete=dict(values)
                    incomplete.pop(next(iter(incomplete)))
                    with self.assertRaises(ValueError):
                        confirmed_withdrawals(incomplete)
                    inconsistent=dict(values)
                    inconsistent[next(k for k,v in values.items() if v=="欠場")]=""
                    with self.assertRaises(ValueError):
                        confirmed_withdrawals(inconsistent)

    def test_multiple_withdrawals_all_venues(self):
        from itertools import combinations, permutations
        from official_zero_odds_v2 import confirmed_withdrawals
        keys=list(permutations("123456",3))
        for venue in range(1,25):
            for count in range(4):
                for lanes in combinations("123456",count):
                    with self.subTest(venue=venue,withdrawn=lanes):
                        values={"-".join(p):"欠場" if set(lanes).intersection(p) else "12.3" for p in keys}
                        self.assertEqual(confirmed_withdrawals(values),list(map(int,lanes)))
        with self.assertRaises(ValueError):
            confirmed_withdrawals({"-".join(p):"欠場" for p in keys})

    def test_unknown_order(self):
        self.assertEqual(parse_start_order("<html></html>")["status"],"unverified")

    def race_fixture(self):
        self.program.update(date="2026-12-01",venue=13,race=1)
        return '<ul class="tab3">'+''.join(f'<li><a href="/owpc/pc/race/{name}?rno=1&amp;jcd=13&amp;hd=20261201">link</a></li>' for name in ("racelist","raceresult"))+'</ul>'
    def test_race_identity_valid(self):
        verify_race_identity(self.race_fixture(),self.program)
    def test_wrong_date(self):
        html=self.race_fixture().replace("20261201","20261130")
        with self.assertRaises(ValueError):
            verify_race_identity(html,self.program)
    def test_wrong_venue(self):
        html=self.race_fixture().replace("jcd=13","jcd=12")
        with self.assertRaises(ValueError):
            verify_race_identity(html,self.program)
    def test_wrong_race(self):
        html=self.race_fixture().replace("rno=1","rno=2")
        with self.assertRaises(ValueError):
            verify_race_identity(html,self.program)
    def test_missing_identity(self):
        self.race_fixture()
        with self.assertRaises(ValueError):
            verify_race_identity("<html></html>",self.program)
    def test_official_start_headings(self):
        html=self.html.replace("<th>進入</th>","<th>スタート展示</th><th>コース</th><th>並び</th>")
        self.assertEqual(parse_start_order(html)["order"],[1,6,2,3,4,5])

if __name__=="__main__":
    unittest.main(verbosity=2)
