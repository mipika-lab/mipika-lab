"""Conservative carry-forward of verified final qualification snapshots."""
from datetime import date
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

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

def save_final(root, feed):
    if feed.get("meeting_verified") is not True or feed.get("qualification_final_snapshot") is not True or not feed.get("rows"):
        return False
    start=date.fromisoformat(feed["meeting_start"])
    source=date.fromisoformat(feed["source_data_date"])
    if source < start:
        return False
    dest=Path(root)/start.isoformat()/f'{int(feed["venue"]):02}.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        old=json.loads(dest.read_text())
        if old["meeting_title"] != feed["meeting_title"] or old["source_data_date"] > feed["source_data_date"]:
            return False
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(feed,ensure_ascii=False),encoding="utf-8")
    tmp.replace(dest)
    return True

def restore_final(root, **identity):
    start=date.fromisoformat(identity["meeting_start"])
    path=Path(root)/start.isoformat()/f'{int(identity["venue"]):02}.json'
    if not path.exists():
        return None
    return carry_final(json.loads(path.read_text()),**identity)

def restore_reviewed(root, rules, *, day, venue, title, meeting_start):
    # Only an independently verified meeting review may authorize restoration.
    if rules.get("official_verified") is not True or rules.get("date") != day or rules.get("venue") != venue or rules.get("meeting_title") != title:
        return None
    if rules.get("meeting_id") != f"{venue}:{meeting_start}":
        return None
    phase=rules.get("phase")
    return restore_final(root,day=day,venue=venue,title=title,meeting_start=meeting_start,phase=phase)

class TestCarry(unittest.TestCase):
    def test_guards(self):
        p=dict(venue=17,meeting_title="test",meeting_start="2026-12-02",source_data_date="2026-12-04",meeting_verified=True,qualification_final_snapshot=True,rows=[dict(registration=1234)])
        args=dict(day="2026-12-06",venue=17,title="test",meeting_start="2026-12-02",phase="semifinal")
        with TemporaryDirectory() as root:
            self.assertTrue(save_final(root,p))
            self.assertTrue(restore_final(root,**args)["carried_forward"])
            review=dict(official_verified=True,date=args["day"],venue=17,meeting_title="test",meeting_id="17:2026-12-02",phase="semifinal")
            identity={k:v for k,v in args.items() if k!="phase"}
            self.assertTrue(restore_reviewed(root,review,**identity)["carried_forward"])
            self.assertIsNone(restore_reviewed(root,dict(review,official_verified=False),**identity))
            self.assertIsNone(restore_final(root,**dict(args,meeting_start="2026-12-06")))
        self.assertTrue(carry_final(p,**args)["carried_forward"])
        self.assertFalse(carry_final(p,**args)["border_active"])
        for change in (dict(phase="qualification"),dict(meeting_start="2026-12-06"),dict(title="other"),dict(venue=18)):
            self.assertIsNone(carry_final(p,**dict(args,**change)))
        self.assertIsNone(carry_final(dict(p,meeting_verified=False),**args))
        self.assertIsNone(carry_final(dict(p,qualification_final_snapshot=False),**args))

if __name__=="__main__":
    unittest.main()
