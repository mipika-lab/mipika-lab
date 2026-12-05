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
                results[task] = runner(commands[task], timeout=180, check=False).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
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
    args=parser.parse_args()
    if args.self_test:
        unittest.main(argv=[sys.argv[0]])
    else:
        parser.error("Live execution is not enabled in validation build")
