import unittest
from parse_results import parse
from collect_targeted_fl_history import candidates

class LateArchiveTest(unittest.TestCase):
    def test_actual_rejected_rows(self):
        for row,lane,reg,kind in [
            ("L1  2 5323 香 川  陽 太 70   31  6.84   2   L .        .  .",2,"5323","L1"),
            ("L1  1 3993 永 井  聖 美 11   27  6.65   1   L .        .  .",1,"3993","L1"),
            ("L0  6 5201 村 上  宗太郎 14   40  6.74   6   L .        .  .",6,"5201","L0"),
            ("L0  6 5201 村 上  宗太郎 14   40  6.74   L .        .  .",6,"5201","L0"),
        ]:
            with self.subTest(row=row):
                lines=["11KBGN","第 1 日 2026/12/11","7R 一般 H1800m 晴 風 北 1m 波 1cm","着 艇 登番 選手名 モーター ボート 展示 進入 スタートタイミング レースタイム 逃げ"]
                for i in range(1,7):
                    lines.append(row if i==lane else f"0{i} {i} {4000+i} テスト 12 34 6.80 {i} 0.15 1.50.0")
                lines.append("11KEND")
                rejected=[]
                records=parse("\n".join(lines).encode("cp932"),"2026-12-11",rejected)
                self.assertEqual(rejected,[])
                entry=next(e for e in records[(11,7)]["entries"] if e["lane"]==lane)
                self.assertEqual(entry["finish_status"],kind)
                self.assertEqual(entry["start_status"],"L")
                self.assertIsNone(entry["st"])
                self.assertEqual(entry["course"],lane if "6.74   L" not in row else None)
                self.assertEqual(len(candidates(records,{reg})),int(kind=="L0"))
if __name__=="__main__":unittest.main()
