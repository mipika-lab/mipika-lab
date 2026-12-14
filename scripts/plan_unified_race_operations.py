"""Read-only planning for the reversible unified scheduler."""
import datetime as dt
import json
import os
JST=dt.timezone(dt.timedelta(hours=9))
LANES=("live_races","programs","qualification","top3","fl_cards","fl_periods")
def plan(now,event,mode,scope,enabled,approved,schedule=""):
    now=now.astimezone(JST)
    hour,minute=now.hour,now.minute
    target="tomorrow" if hour>=18 else "today"
    result=dict.fromkeys(LANES,False)
    result["target"]=target
    if event=="pull_request" or not enabled or not approved:return result
    if event=="workflow_dispatch":
        if mode!="live":return result
        for lane in LANES:
            result[lane]=scope=="all" or scope==lane or (scope=="supplements" and lane in ("qualification","top3","fl_cards","fl_periods"))
        return result
    if event!="schedule":return result
    if schedule=="3-58/5 0-14,22-23 * * *":
        result["live_races"]=7<=hour<23 or hour==23 and minute<30
        result["qualification"]=result["live_races"]
        result["fl_cards"]=hour in (7,8,12,16,21,23) and 33<=minute<38
        result["fl_periods"]=hour==7 and 18<=minute<23
        result["top3"]=hour in (6,18,21,23) and 33<=minute<38
    elif schedule=="7,22,37,52 9-16,19-21 * * *":
        result["programs"]=hour>=18 or hour<=1 or 4<=hour<=6
        result["top3"]=hour==6 and 22<=minute<37
    return result
def main():
    result=plan(dt.datetime.now(JST),os.getenv("EVENT",""),os.getenv("MODE",""),os.getenv("SCOPE","all"),os.getenv("ENABLED")=="true",os.getenv("APPROVED")=="true",os.getenv("SCHEDULE",""))
    print(json.dumps(result,ensure_ascii=False))
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        for key,value in result.items():
            f.write(f"{key}={str(value).lower()}\n")
if __name__=="__main__":main()
