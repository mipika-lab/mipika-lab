import unittest
from parse_qualification_candidates import extract,extract_paired_results

class TestVenueTables(unittest.TestCase):
    def test_tokoname_nested_results_and_net_penalty(self):
        html="""<table class="par-table01 group group1"><tr><th>順位</th><th>級別/登録番号/支部 選手名</th><th>得点率</th><th>得点</th><th>減点</th><th colspan="2">早見</th></tr><tr><th colspan="5">節間成績</th></tr>
        <tr><td>1</td><td>A1 5089 /愛知 前田翔</td><td>11.33</td><td>34</td><td></td><td>4</td><td>11</td></tr><tr><td><table class="setsukan_table"><td>１</td><td><div>１</div></td><td>１</td><td>　</td></table></td></tr>
        <tr><td>45</td><td>B2 5475 /静岡 乾仁平</td><td>-2.33</td><td>-7</td><td>10</td><td>3</td><td></td></tr><tr><td><table class="setsukan_table"><td>６</td><td>６</td><td>６</td></table></td></tr></table>"""
        table=extract_paired_results(html)["candidates"][0]
        self.assertEqual(table["rejected"],0)
        self.assertEqual([(r["registration"],r["points"],r["starts"]) for r in table["rows"]],[(5089,34,3),(5475,-7,3)])
        self.assertEqual(extract_paired_results(html.replace("11.33","9.00"))["candidates"][0]["rejected"],1)

    def test_kojima_combined_header_and_net_score(self):
        html="""<table><tr><th rowspan="2">順位</th><th rowspan="2">選手名 登番（級別）</th><th rowspan="2">得点率</th><th rowspan="2">出走回数</th><th colspan="3">得減点</th><th rowspan="2">3周最高タイム</th><th colspan="2">日別成績</th></tr><tr><th>得点</th><th>減点</th><th>計</th><th>初日</th><th>最終日</th></tr>
        <tr><td>1</td><td>田中和也 4357 (A1)</td><td>9.29</td><td>7</td><td>65</td><td></td><td>65</td><td></td><td></td><td></td></tr>
        <tr><td>20</td><td>堀本和也 4732 (A2)</td><td>5.71</td><td>7</td><td>50</td><td>10</td><td>40</td><td></td><td></td><td></td></tr>
        <tr><td>--</td><td>松尾宣邦 3434 (B1)</td><td>帰郷</td><td>6</td><td>21</td><td></td><td>21</td></tr></table>"""
        table=extract(html)["candidates"][0]
        self.assertEqual(table["rejected"],0)
        self.assertEqual([(r["registration"],r["points"],r["starts"]) for r in table["rows"]],[(4357,65,7),(4732,40,7),(3434,None,6)])
        self.assertEqual(extract(html.replace("<td>40</td>","<td>41</td>"))["candidates"][0]["rejected"],1)

if __name__=="__main__": unittest.main()
