"""Local test only. Native roster on the unmodified CN tables."""
import json
import os
from pathlib import Path
import time

OUT = Path(__file__).resolve().parents[1]/"runtime"
PAIR = ("h104", "h113")

def record(s, action, **kw):
    try:
        clock = json.loads((OUT/"quest_clock.json").read_bytes())
    except (FileNotFoundError, ValueError):
        clock = dict(start=time.monotonic(),pid=os.getpid())
    equips = s.characters.equips
    stats = {r: [s.weapons[uid]["weaponID"] for uid in equips[r].values()] for r in PAIR}
    current = [w for _, w in s.equipped.values()]
    distinct = set(equips[PAIR[0]].values()).isdisjoint(equips[PAIR[1]].values())
    event = dict(action=action,role=s.characters.role,sec=round(time.monotonic()-clock["start"],3),
                 pid=clock["pid"],weapons=stats,active=current,disjoint=distinct,**kw)
    with (OUT/"card_events.jsonl").open("a", encoding="utf8") as f:
        print(json.dumps(event, ensure_ascii=True),file=f)

def ready(s):
    if s.settled and not getattr(s,"tan_ready",False):
        s.tan_ready = True
        import growth
        record(s,"ready",before=growth.state(s))

def favorite(s,role,on):
    record(s,"star",selected=role,requested=bool(on),stars=s.avatar.get("stars",[])[:])
