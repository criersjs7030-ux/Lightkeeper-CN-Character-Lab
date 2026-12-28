"""Cosmetic, scene-local echo for the isolated h113 profile.

Uses the same public Avatar fields as the project's local co-op preview.
Only attack poses are echoed. No inventory, movement, cast, hit, or input
events are sent on behalf of the owner. Combat is solely Echo40's job.
"""
import math
import time
from collections import deque

WINDOW = 4.0
MAX_EVENTS = 192
IDLE = ("LowerIdle", "UpperIdle")
CLOSE = {304: 305, 316: 317}
# State.Handle values observed in the independent practice server log.
SWORD = (304, 60, 2203)
GUN = (316, 0, 100001)


def state40(s, eid, name, args):
    """Only consume initial state requests for the temporary visual entity."""
    a = getattr(getattr(s, "abilities", None), "osiris", None)
    motion = getattr(getattr(a, "echo40", None), "motion", None)
    if not isinstance(motion, Motion40) or not isinstance(args, (list, tuple)):
        return False
    if name == "State.GetStateDataFromClient" and args:
        return motion.sync(args[0])
    if eid == getattr(s, "avatar_id", None) and name == "State.Handle":
        motion.record(time.monotonic(), name, *args)
    return False


def _attack(args):
    # Project only known fields onto a fresh object. Never copy an arbitrary
    # state name, owner/target id, input flag or extra client parameters.
    if not args or type(args[0]) is not int:
        return
    op = args[0]
    if op in (305, 317):
        return op, None
    if op not in (304, 316) or len(args) != 2 or not isinstance(args[1], dict):
        return
    data = args[1]
    key = (op, data.get("fireType"), data.get("skillID"))
    if key == SWORD:
        return op, dict(fireType=60, skillID=2203)
    if key == GUN:
        t = data.get("prepareTime", 0.)
        if type(t) in (int, float) and 0 <= t <= 5:
            return op, dict(fireType=0, skillID=100001, prepareTime=float(t))


def _props(s, dawn):
    # Check the role alias before constructing the remote avatar. An incomplete
    # loadout never falls back to Wolf or the source character's rig id.
    look = s.characters.looks()
    if (look.get("Role_roleID"), look.get("charid"), look.get("Reliquary_nowReliquaryID")) != ("h113", "a113", 113):
        return
    ids = {}
    items = {}
    for slot in ("kinetic", "energy"):
        pair = s.equipped.get(slot)
        if pair and len(pair) == 2 and pair[0] and pair[1]:
            ids[slot] = pair[0]
            items[slot] = dict(weaponID=pair[1], dyeColor=0)
    if not ids:
        return
    uid, relic = s.characters.relic()
    if not uid or relic.get("weaponID") != "relic113":
        return
    ids["superability"] = uid
    items["superability"] = dict(weaponID="relic113", dyeColor=0)
    slot = "superability" if dawn else s.slot
    if slot not in ids:
        return
    # Keep only the local display fields. The inventory and progression data
    # are deliberately absent, just as they are for a remote player.
    return dict(name="时间分身", uid=2 if str(s.avatar.get("roleid")) == "1" else 1,
                charid="a113", bodyType=look.get("bodyType", 0), level=1,
                pronoun=0, voice=0, camp=2, hp=100., maxhp=100., shield=100., maxshield=100.,
                Role_roleID="h113", Role_lastFormalRoleId="h113", Reliquary_nowReliquaryID=113,
                Equip_weaponUid=ids, Equip_showWeaponItems=items, Weapon_usingSlot=slot)



def _skin_clock40(route, start, pulse=None, wave=None):
    from pathlib import Path
    import os, struct, tempfile
    if os.getenv("H113_TALENTS40") != "1":
        return False
    home = Path(__file__).resolve().parent
    if home.name != "server_hand23" or home.parent.name != "play_avatar16" or not os.getenv("DRGATE_DB"):
        return False
    from roster18 import require_profile
    try:
        dst=require_profile(home).with_name("pose40.bin")
        if dst.resolve()!=dst or dst.is_symlink() or (dst.exists() and dst.stat().st_nlink!=1):
            return False
        with tempfile.NamedTemporaryFile(dir=dst.parent,prefix=".pose40-",delete=False) as out:
            tmp=Path(out.name)
            # The original 16-byte clock stays intact. The optional tail is
            # a cosmetic receipt; it cannot initiate damage or player inputs.
            out.write(struct.pack("<IId",0x45433430,route,start))
            if pulse is not None or wave is not None:
                out.write(struct.pack("<d3fI", *(pulse or (0.,0.,0.,0.,0))))
            if wave is not None:
                out.write(struct.pack("<d3fI", *wave))
        try:
            os.replace(tmp,dst)
        finally:
            tmp.unlink(missing_ok=True)
        return True
    except (OSError,RuntimeError,ValueError):
        return False


class Motion40:
    def __init__(self, actor):
        self.actor = actor
        self.eid = self.guid = self.scene = self.origin = None
        self.history = deque()
        self.pending = deque()
        self.anchor = self.held = None
        self.started = self.synced = False
        self.end = 0.
        self.sent = 0
        self.skin40 = False

    def _log(self, msg):
        log = getattr(self.actor.s, "log", None)
        if callable(log):
            log("h113 echo40 visual " + msg)

    def _trim(self, now):
        while self.history and self.history[0][0] < now - WINDOW:
            _, op, data = self.history.popleft()
            self.anchor = (op, data) if op in CLOSE else None

    def record(self, now, op, *args):
        if self.started or op != "State.Handle":
            return
        event = _attack(args)
        if event is None:
            return
        cmd, data = event
        if cmd in CLOSE:
            self.held = cmd
        elif CLOSE.get(self.held) == cmd:
            self.held = None
        else:
            return
        self._trim(now)
        if len(self.history) == MAX_EVENTS:
            self.history.popleft()
        self.history.append((now, cmd, data))

    def _valid(self):
        a, s = self.actor, self.actor.s
        return (self.eid is not None and self.eid != s.avatar_id
                and self.guid is not None and s.guids.get(self.eid) == self.guid
                and self.scene == a.scene22() and a.active() and a.ready())

    def start(self, now):
        if self.started:
            return False
        self.started = True
        self.end = now + WINDOW
        a, s = self.actor, self.actor.s
        self.scene = a.scene22()
        if (not a.active() or not a.ready() or not a.talent20(6)
                or not getattr(s, "space_id", None) or getattr(s, "echo40_visual_eid", None)
                or not all(callable(getattr(s, x, None)) for x in ("create_in_space","remove_entity","entity_call"))):
            return False
        dawn = a.super_on()
        self.route40 = 1842 if dawn else 1845
        self.serial40, self.pulse40 = 0, -1.
        self.receipt40 = self.wave40 = None
        if _skin_clock40(self.route40, now):
            self.skin40=True
            self.history.clear()
            self._log("local pose clock active")
            return True
        try:
            props = _props(s, dawn)
            if not props:
                self._log("skipped identity/weapon")
                return False
            self._trim(now)
            opening = 304 if dawn else 316
            if self.anchor and self.anchor[0] == opening:
                self.pending.append((now, *self.anchor))
            for t, cmd, data in self.history:
                if cmd in (opening, CLOSE[opening]):
                    self.pending.append((t + WINDOW, cmd, data))
            self.history.clear()
            x, y, z = s.position
            r = s.yaw
            if not all(math.isfinite(v) for v in (x, y, z, r)):
                return False
            # Separate the two silhouettes. The visual has no AI, target,
            # player controller, health tracking, or training registration.
            self.origin = (x + 1.35*math.cos(r) + 1.5*math.sin(r), y,
                           z - 1.35*math.sin(r) + 1.5*math.cos(r))
            props["rotation"] = [0., math.degrees(r), 0.]
            eid = s.create_in_space("Avatar", props, self.origin)
            if not isinstance(eid, bytes) or eid == s.avatar_id or eid not in s.guids:
                return False
            self.eid, self.guid = eid, s.guids[eid]
            s.echo40_visual_eid = eid
            self._log(f"spawn a113 slot={props['Weapon_usingSlot']} events={len(self.pending)}")
            a.fx("e113p_mirage", self.origin, .42, .62)
            return True
        except Exception as exc:
            self._log("skip " + type(exc).__name__)
            self.cancel()
            return False

    def sync(self, who):
        if self.eid is None or who != self.eid.decode():
            return False
        try:
            if self._valid():
                self.actor.s.entity_call("State.SyncStateData", who,
                    dict(activeStateKeys=list(IDLE), activeStateParams={},
                         suspendStateKeys=[], suspendStateParams={}), eid=self.eid)
                self.synced = True
                self._log("ready")
            else:
                self.cancel()
        except Exception as exc:
            self._log("sync " + type(exc).__name__)
            self.cancel()
        return True

    def _forecast(self, now):
        # Look ahead only inside the frozen four seconds. Never pop a credit,
        # acquire a gameplay target or send damage from this visual path.
        a = self.actor
        echo = getattr(a, "echo40", None)
        if echo is None or self.route40 != 1842 or self.scene != a.scene22():
            return
        item = next((v for v in echo.queue if v.primary and v.source == 40061), None)
        if item is None:
            return
        due = item.at + WINDOW
        if not 0. < due-now <= .29 or (self.wave40 and self.wave40[0] == due):
            return
        try:
            target = echo.select(item)
            pos = a.s.places.get(target) if target is not None else None
            if pos is None:
                return
            x,y,z = map(float, pos[:3])
            if not all(math.isfinite(v) and abs(v)<1.e6 for v in (x,y,z)):
                return
            wave = (due,x,y+1.,z,self.serial40+1)
            if _skin_clock40(self.route40, self.end-WINDOW, self.receipt40, wave):
                self.wave40 = wave
        except (TypeError,ValueError,OverflowError,AttributeError,KeyError):
            return

    def advance(self, now):
        if self.skin40:
            if now < self.end:
                self._forecast(now)
            return
        if self.eid is None:
            return
        try:
            if not self._valid() or now >= self.end:
                self.cancel()
                return
            if not self.synced:
                return
            while self.pending and self.pending[0][0] <= now + 1.e-7:
                _, cmd, data = self.pending.popleft()
                params = () if data is None else (data,)
                self.actor.s.entity_call("State.HandleFromRPC", cmd, *params, eid=self.eid)
                self.sent += 1
        except Exception as exc:
            self._log("pose " + type(exc).__name__)
            self.cancel()

    def impact(self, now, target, how):
        # No visual duplication for the secondary resonance and mark receipts.
        if how not in (40061, 40063) or not self.started or now > self.end + .2:
            return
        a, s = self.actor, self.actor.s
        try:
            if self.scene != a.scene22() or not a.active():
                return
            pos = s.places.get(target)
            if pos is None:
                return
            try:
                x, y, z = map(float, pos[:3])
            except (TypeError,ValueError,OverflowError):
                return
            if not all(math.isfinite(v) and abs(v)<1.e6 for v in (x,y,z)):
                return
            # A single area hit lights the blade once, while targets keep
            # their separate contact flashes. No change to combat receipts.
            if self.skin40 and now-self.pulse40 >= .032 and now < self.end:
                serial = self.serial40 + 1
                contact = (now,x,y+1.,z,serial)
                if _skin_clock40(self.route40, self.end-WINDOW, contact):
                    self.receipt40, self.wave40 = contact, None
                    self.serial40, self.pulse40 = serial, now
            a.fx("e113a1_boom2" if how == 40061 else "e113a2_jingu",
                 pos, .28 if how == 40061 else .14, .36 if how == 40061 else .21)
        except Exception as exc:
            self._log("contact " + type(exc).__name__)

    def cancel(self):
        self.started = False
        if self.skin40:
            _skin_clock40(0,0.)
            self.skin40=False
            self._log("local pose clock stopped")
        s = self.actor.s
        eid, guid = self.eid, self.guid
        self.eid = self.guid = self.origin = None
        self.history.clear()
        self.pending.clear()
        self.anchor = self.held = None
        if eid is None or eid == getattr(s, "avatar_id", None):
            return
        try:
            if guid is not None and s.guids.get(eid) == guid:
                s.remove_entity(eid)
        except Exception as exc:
            self._log("remove " + type(exc).__name__)
        finally:
            if getattr(s, "echo40_visual_eid", None) == eid:
                s.echo40_visual_eid = None
            self._log(f"exit ready={int(self.synced)} poses={self.sent}")
