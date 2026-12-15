"""Read-only planning for the reversible unified scheduler."""
import datetime as dt
import json
import os
JST=dt.timezone(dt.timedelta(hours=9))
LANES=("live_races","programs","qualification","top3","fl_cards","fl_periods","history")
def plan(now,event,mode,scope,enabled,approved,schedule="",ref="refs/heads/main"):
    now=now.astimezone(JST)
    hour,minute=now.hour,now.minute
    target="tomorrow" if hour>=18 else "today"
    result=dict.fromkeys(LANES,False)
    result["target"]=target
    result["assignment"]=False
    if event=="pull_request" or not approved or ref!="refs/heads/main":return result
    if not enabled and not (event=="workflow_dispatch" and mode=="pilot"):return result
    if event=="workflow_dispatch":
        if mode not in ("live","pilot"):return result
        for lane in LANES:
            result[lane]=scope=="all" or scope==lane or (scope=="supplements" and lane in ("qualification","top3","fl_cards","fl_periods"))
        result["assignment"]=mode=="pilot" and result["history"]
        return result
    if event!="schedule":return result
    if schedule=="3-58/5 0-14,22-23 * * *":
        result["live_races"]=7<=hour<23 or hour==23 and minute<30
    elif schedule=="4-59/5 0-14,22-23 * * *":
        result["qualification"]=7<=hour<23 or hour==23 and minute<30

    elif schedule in ("7,22,37,52 9-16 * * *","7,22,37,52 19-21 * * *"):
        result["programs"]=hour>=18 or hour<=1 or 4<=hour<=6
        result["top3"]=result["programs"]
    elif schedule=="15 9,12,14,21 * * *":
        result["programs"]=True
        result["top3"]=True
    elif schedule=="35 9,12,14,21 * * *":
        result["top3"]=True
    elif schedule=="35 21,23,3,7,12,14 * * *":
        result["fl_cards"]=True
    elif schedule=="20 22 * * *":
        result["fl_periods"]=True
    elif schedule in ("3,13,23,33,43,53 * * * *","0 10 * * 5"):
        result["history"]=True
        result["assignment"]=schedule=="0 10 * * 5"
    return result
def main():
    result=plan(dt.datetime.now(JST),os.getenv("EVENT",""),os.getenv("MODE",""),os.getenv("SCOPE","all"),os.getenv("ENABLED")=="true",os.getenv("APPROVED")=="true",os.getenv("SCHEDULE",""),os.getenv("REF",""))
    print(json.dumps(result,ensure_ascii=False))
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        for key,value in result.items():
            f.write(f"{key}={str(value).lower()}\n")
if __name__=="__main__":main()
