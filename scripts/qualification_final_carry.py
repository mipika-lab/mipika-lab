"""Conservative carry-forward of verified final qualification snapshots."""
from datetime import date
import unittest

def carry_final(previous, *, day, venue, title, meeting_start, phase):
    if phase not in ("semifinal", "final"):
        return None
    if not previous or previous.get("meeting_verified") is not True or previous.get("qualification_final_snapshot") is not True:
        return None
    if previous.get("venue") != venue or previous.get("meeting_title") != title or previous.get("meeting_start") != meeting_start:
        return None
    try:
        if not date.fromisoformat(meeting_start) <= date.fromisoformat(previous["source_data_date"]) < date.fromisoformat(day):
            return None
    except (KeyError, TypeError, ValueError):
        return None
    if not previous.get("rows"):
        return None
    return dict(previous, display_date=day, carried_forward=True, border_active=False)

class TestCarry(unittest.TestCase):
    def test_guards(self):
        p=dict(venue=17,meeting_title="test",meeting_start="2026-12-02",source_data_date="2026-12-04",meeting_verified=True,qualification_final_snapshot=True,rows=[dict(registration=1234)])
        args=dict(day="2026-12-06",venue=17,title="test",meeting_start="2026-12-02",phase="semifinal")
        self.assertTrue(carry_final(p,**args)["carried_forward"])
        self.assertFalse(carry_final(p,**args)["border_active"])
        for change in (dict(phase="qualification"),dict(meeting_start="2026-12-06"),dict(title="other"),dict(venue=18)):
            self.assertIsNone(carry_final(p,**dict(args,**change)))
        self.assertIsNone(carry_final(dict(p,meeting_verified=False),**args))
        self.assertIsNone(carry_final(dict(p,qualification_final_snapshot=False),**args))

if __name__=="__main__":
    unittest.main()
