"""Independent task runner for collection v3. No production writes by default."""
import argparse
import datetime as dt
import subprocess
import sys
import unittest

JST = dt.timezone(dt.timedelta(hours=9))

def plan(now):
    minute = now.hour * 60 + now.minute
    tasks = []
    if 450 <= minute < 1410:
        tasks.extend(("deadlines", "exhibition", "ai", "qualification"))
    return tasks

def execute(tasks, commands, runner=subprocess.run, attempts=2):
    results = {}
    for task in tasks:
        if task == "exhibition" and results.get("deadlines") is not True:
            results[task] = False
            continue
        if task == "ai" and results.get("exhibition") is not True:
            results[task] = False
            continue
        results[task] = False
        for attempt in range(attempts):
            try:
                if task == "ai":
                    refresh=runner(commands["deadlines"],timeout=180,check=False)
                    if refresh.returncode != 0:
                        continue
                results[task] = runner(commands[task], timeout={"deadlines":180,"exhibition":600,"ai":180}.get(task,180), check=False).returncode == 0
            except (OSError, subprocess.TimeoutExpired) as exc:
                print(f'{task}: {type(exc).__name__}', flush=True)
                results[task] = False
            if results[task]:
                break
    return results

class Tests(unittest.TestCase):
    def test_retry(self):
        from types import SimpleNamespace
        calls = []
        def runner(cmd, **kwargs):
            calls.append(cmd)
            return SimpleNamespace(returncode=int(len(calls)==1))
        self.assertEqual(execute(["deadlines"], {"deadlines":["test"]}, runner), {"deadlines":True})
        self.assertEqual(len(calls),2)

    def test_window(self):
        self.assertFalse(plan(dt.datetime(2026,12,5,7,29,tzinfo=JST)))
        self.assertIn("exhibition",plan(dt.datetime(2026,12,5,7,30,tzinfo=JST)))
        self.assertFalse(plan(dt.datetime(2026,12,5,23,30,tzinfo=JST)))
    def test_isolation(self):
        from types import SimpleNamespace
        tasks=["deadlines","exhibition","ai","qualification"]
        commands={t:[t] for t in tasks}
        result=execute(tasks,commands,lambda cmd,**kw: SimpleNamespace(returncode=int(cmd[0]=="exhibition")))
        self.assertEqual(result,dict(deadlines=True,exhibition=False,ai=False,qualification=True))
    def test_deadline_failure(self):
        from types import SimpleNamespace
        tasks=["deadlines","exhibition","ai","qualification"]
        result=execute(tasks,{t:[t] for t in tasks},lambda cmd,**kw: SimpleNamespace(returncode=int(cmd[0]=="deadlines")))
        self.assertEqual(result,dict(deadlines=False,exhibition=False,ai=False,qualification=True))

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--live-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        unittest.main(argv=[sys.argv[0]])
    elif args.live_test:
        import json
        now=dt.datetime.now(JST)
        day=now.date().isoformat()
        commands={
            "deadlines":[sys.executable,"scripts/collect_deadlines.py","--date",day,"--max-age-seconds","0"],
            "exhibition":[sys.executable,"scripts/collect_race_conditions.py"],
            "ai":[sys.executable,"scripts/publish_integrated_ai.py"],
        }
        tasks=[t for t in plan(now) if t in commands]
        if not tasks:
            print("Outside live collection window")
            sys.exit(0)
        results=execute(tasks,commands)
        print(json.dumps(results))
        sys.exit(0 if all(results.values()) else 1)
    else:
        parser.error("Choose --self-test or --live-test")
