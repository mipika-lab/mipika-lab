import unittest
import datetime as dt
from build_ai_training_rows import build_rows
from build_live_ai_features import features

class LiveFeaturesTests(unittest.TestCase):
    def test_empty_history_uses_only_program(self):
        program=dict(date="2026-12-04",venue=1,race=1,
            entries=[dict(lane=i,registration=str(1000+i),motor_number=i) for i in range(1,7)])
        rows=features(program,[],{})
        self.assertEqual(len(rows),6)
        self.assertTrue(all(r["prior_starts"]==0 for r in rows))
        self.assertTrue(all("won" not in r for r in rows))

    def test_matches_original_training_replay(self):
        day=dt.date(2026,12,12)
        def card(d,v,n,shift=0):
            return dict(date=d.isoformat(),venue=v,race=n,entries=[dict(lane=i,registration=str(1000+(i+shift-1)%6+1),motor_number=i,finish=(i+shift-1)%6+1,st=i/100,start_status="normal" if i!=6 else "F") for i in range(1,7)])
        program=card(day,1,3)
        cards=[card(day-dt.timedelta(days=x),v,1,x%6) for x in (1,10,30,31,100,365,366) for v in (1,2)]
        cards += [card(day,1,1),card(day+dt.timedelta(days=1),1,1)]
        cycles={"1":"2026-09-01"}
        fake=dict(date=program["date"],venue=1,race=3,entries=[dict(lane=e["lane"],registration=e["registration"],motor_number=e["motor_number"],finish=1 if e["lane"]==1 else 2,st=None,start_status=None) for e in program["entries"]])
        old=[r for r in build_rows([c for c in cards if c["date"]<program["date"]]+[fake],motor_cycle_starts=cycles) if (r["date"],r["venue"],r["race"])==(program["date"],1,3)]
        for row in old: row.pop("won")
        self.assertEqual(features(program,cards,cycles),old)
        from build_live_ai_features import HistoryIndex
        self.assertEqual(features(program,HistoryIndex(day,cards),cycles),old)


    def test_index_reuse_all_venues_and_timing(self):
        from build_live_ai_features import HistoryIndex
        from backtest_ai_trifecta import motor_adjusted_probabilities,select
        from time import perf_counter
        day=dt.date(2026,12,12)
        def card(d,v,n):
            return dict(date=d.isoformat(),venue=v,race=n,entries=[
                dict(lane=i,registration=str(1000+((v*12+n*6+i)%300)),
                     motor_number=(n*6+i)%60+1,finish=i,st=i/100,start_status="normal")
                for i in range(1,7)])
        cards=[card(day-dt.timedelta(days=x),v,n) for x in range(1,61)
               for v in range(1,25) for n in range(1,13)]
        cards += [card(day,1,1),card(day+dt.timedelta(days=1),2,1),
                  card(day-dt.timedelta(days=366),1,1)]
        programs=[card(day,v,3) for v in range(1,25)]
        cycles={str(v):"2026-11-12" for v in range(1,25)}
        start=perf_counter()
        baseline=[features(p,cards,cycles) for p in programs]
        repeated=perf_counter()-start
        start=perf_counter()
        index=HistoryIndex(day,cards)
        indexed=[features(p,index,cycles) for p in programs]
        elapsed=perf_counter()-start
        self.assertEqual(baseline,indexed)
        self.assertEqual(sum(index.starts.values()),60*24*12*6)
        for old,new in zip(baseline,indexed):
            self.assertEqual(select(motor_adjusted_probabilities(old,index.wins,index.starts)),
                             select(motor_adjusted_probabilities(new,index.wins,index.starts)))
        print(f"History benchmark: {len(cards)} cards, 24 venues, repeated={repeated:.4f}s, shared={elapsed:.4f}s, ratio={repeated/max(elapsed,1e-9):.2f}x")
        with self.assertRaisesRegex(ValueError,"History index date mismatch"):
            features(card(day+dt.timedelta(days=1),1,3),index,cycles)

if __name__=="__main__":unittest.main()
