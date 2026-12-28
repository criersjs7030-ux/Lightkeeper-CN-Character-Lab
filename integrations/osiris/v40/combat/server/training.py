"""Wolfpack TrainingGround, native console and damage history for V23 only.

All per-visit state is ephemeral. Spawn at the previously exercised firing line
with a stationary captain already selected. No companion display is required.
"""
import math
import time

import cn_range

SPACE, SCRIPT, ENTITY = 9982, "TrainingGround", "WorldGuildRangeDataEntity"
SPAWN = (-25.5, -10.8, -74.6), 0.0
ENTER, CHOOSE, AMMO, CHARGE = 145, 133, 144, 126  # InteractData
# The CN client confirmed the charge pillar with 99 despite its configured
# 126. This is a completion value, not an instruction to refill the avatar.
# Its meaning comes exclusively from the object registered in this visit.
CN_CONFIRM = 99
AMMO_FULL = "TID_MainScreen_PY_BattleLackOfAmmo.py_1"
PANEL = "ClanMonsterMainUIProxy"
OWN = 1001  # avatar2level: a copy of the place that belongs to one player. While he has one, the display counts for him
SPOTS = cn_range.NEAR
DAWN = frozenset((171, 2203, 2204, 2207, 2208, 33003, 40061, 40062, 40063, 40064))
NO_LIST = 1  # PropItem.oper: a list without anything
RANKS = 2107, 2011, 2108, 2125, 2109  # the statues of the best players of a clan: nobody
STATUES = {"木桩": [2107], "木桩1": [2108], "木桩2": [2109], "木桩3": [2125], "木桩4": [2021, 2022]}  # which rank each one shows (rankList)
KINDS = {"SceneEffect", "SceneModelEffect", "InteractDressEntity", "SupplyPoint", "InteractEntity", "TrackBall", "GuildRangeSpiling",
         "GuildRangeChargeSpiling"}
UNUSED = "传送台"  # a platform that leads somewhere: not there in the recording
TARGET = {"maxhp": 1682500.0, "hp": 1682500.0, "charid": "s4407", "camp": 3, "sunshinePrefabID": "hongsejiemifeiji", "rank": "Normal",
          "materialIDOnCreate": "sm70182", "mechanicsTemplate": "UnlimitedHP_Destructible", "shapeType": 1, "shapeArgs": [0.6, 0.6, 0.6],
          "shapeOffset": [0.0, 0.0, 0.0], "MovingEnt_curRot": [0.0, 90.0, 0.0], "MovingEnt_speed": 0.0, "featureType": 1}
SOFT = "Common_Fallen_Dreg_Pistol_Normal"  # such a target takes as much as one of these; ours
ENOUGH = 30.0  # so long after the last hit a count is over
EMPTY = {name: 0.0 for name in ("lastDamage", "totalDamage", "weaponDamage", "baseSkillDamage", "superBilityDamage", "lastDamTime", "startTime",
                                "finishTime", "stopStartTime", "stopEndTime", "lastDis", "dps")}
GONE = "TID_Clan_PY_ShootingRange_Reset_Level"


def scripts():
    """For DRGATE_LEVELS (enemies.py)."""
    return [SCRIPT]


class Training(cn_range.Controls):
    """The visit of a session's player."""
    def __init__(self, session):
        self.session = session
        self.generation = 0
        self.leave()

    def leave(self):
        if getattr(self, "data", None):
            self.generation += 1
        self.auto_target=False
        self.started = self.latest = None
        self.hits = self.weak = 0
        self.config = cn_range.DEFAULTS.copy()
        self.targets, self.pillars = set(), set()
        self.data, self.scene, self.fell = None, None, False
        self.balls, self.supplies = {}, set()  # targets that never break -> their health; where there is ammunition
        self.count, self.counts = None, 0  # what he has done since the first hit, and how many counts there were
        self.chosen = {}  # the enemies that he wanted: {activity: {spot: kind}}

    def enter(self):
        import haven
        self.session.enter_space(SPACE, *SPAWN, {"exitSpaceNo": haven.HAVEN})

    def arrive(self):
        import strikes
        self.leave()
        if self.session.spaceno != SPACE:
            return
        try:
            level = strikes.level(SCRIPT)
        except OSError:
            self.session.log(f"training: the level script {SCRIPT} is missing beside the isolated training module")
            return
        self.data = self.session.create_in_space(ENTITY, {
            "createTime": time.time(), "gameTime": -1.0, "avatar2level": {}, "damStatistics": {},
            "roleData": {rank: {"ownerID": "", "ownerUID": 0, "roleData": "", "score": 0.0} for rank in RANKS}}, self.session.position)
        for key, thing in level.things.items():
            if thing["Type"] in KINDS and UNUSED not in thing["Edit"]["editName"]:
                self.create(level, key, thing)
        self.auto_target=True
        self.ready23()

    def ready23(self):
        # The native private lane is available once both arrival events
        # have run. Do not spawn twice when the client repeats either one.
        if self.auto_target and self.active() and getattr(self.session,'settled',False):
            self.auto_target=False
            if not self.chosen:self.place({0: {0: cn_range.CAPTAIN}}, cn_range.DEFAULTS)

    def create(self, level, key, thing):
        import haven
        name, cls = thing["Edit"]["editName"], thing["Type"]
        props = {"belongEtsName": level.script, "instanceID": key, "entityKey": key, "createTime": time.time(), "rotation": list(level.turn(thing))}
        if cls == "SupplyPoint":
            props.update(haven.usable(AMMO), GuideUI_style=6, GuideUI_visible=1, GuideUI_showDistance=10, GuideUI_template="ZhongXingZiTan",
                         skillRecover=0)
        elif cls == "InteractEntity":
            props.update(haven.usable(CHOOSE, PANEL), GuideUI_offset=[0.0, 2.2, 0.0], GuideUI_visible=1, GuideUI_showDistance=20)
        elif cls == "TrackBall":
            props.update(TARGET)
        elif cls == "GuildRangeSpiling":
            props.update(rankList=STATUES.get(name, []), scale=1.5, Interact_num=-1)
        elif cls == "GuildRangeChargeSpiling":
            props.update(haven.usable(CHARGE), GuideUI_visible=1, GuideUI_showDistance=10)
        elif cls == haven.SEAT:
            props.update(haven.usable(haven.SIT), dressID=haven.SEATED, currentUseAvatarID="")
        eid = self.session.create_in_space(cls, props, level.place(thing))
        if cls == "SupplyPoint":
            self.supplies.add(eid)
        elif cls == "GuildRangeChargeSpiling":
            self.pillars.add(eid)
        elif cls == "TrackBall":
            self.balls[eid] = TARGET["hp"]
        elif cls == haven.SEAT:
            self.session.haven.used[eid] = thing["Property"]

    def use(self, eid, choice):
        """The player does something with a thing, or has asked Bazinet to let him in."""
        if choice == ENTER and not self.active():
            self.enter()
            return
        s = self.session
        if (not self.active() or not s.arrived or not s.settled or s.combat.dead
                or s.avatar_id not in s.guids or eid not in s.in_space):
            return
        if eid in self.pillars and choice in (CHARGE, CN_CONFIRM):
            filled = self.recharge()
            s.log(f"training: pillar choice={choice} slots={sorted(filled)}")
        elif eid in self.supplies and choice in (AMMO, CN_CONFIRM):
            added = self._supply_heavy()
            s.log(f"training: supply choice={choice} heavy_added={added}")

    def maintain_primary(self, slot, magazine):
        """Keep white reserves full without changing loaded rounds or granting a pickup."""
        if not self.active() or slot not in ("kinetic", "energy"):
            return
        s = self.session
        ammo = s.ammo.get(slot)
        if not ammo or tuple(s.equipped.get(slot, ())) != (ammo[0], ammo[1]):
            return
        import combat
        if combat.table("WeaponData").get(ammo[1], {}).get("ammoType") == 1:
            ammo[3] = max(ammo[3], magazine(ammo[1])[1])

    def _supply_heavy(self):
        """Top up the active character's heavy reserve, even when stowed."""
        import combat, prologue
        s = self.session
        weapons = combat.table("WeaponData")
        added, eligible = 0, False
        for slot, (uid, weapon) in s.equipped.items():
            if weapons.get(weapon, {}).get("ammoType") != 3:
                continue
            ammo = s.ammo.get(slot)
            # A stale ammo row left behind by a weapon/role change is not
            # authority to modify the old item or manufacture a new one.
            if not ammo or ammo[:2] != [uid, weapon]:
                continue
            eligible = True
            capacity = prologue.magazine(weapon)[1]
            more = capacity - ammo[3]
            if more <= 0:
                continue
            ammo[3] = capacity
            s.show_ammo(slot)
            s.entity_call("Weapon.OnAmmoAdd", weapon, more, 2, eid=s.avatar_id)
            added += more
        if eligible and not added:
            s.entity_call("ShowTips", AMMO_FULL, eid=s.avatar_id)
        return added

    # ---- the enemies ----
    def back(self):
        """No enemies any more: he is among the others again."""
        import gate
        self.clear()
        if self.chosen:
            self.chosen = {}
            self.session.set_props(self.session.avatar_id, {"aoiLevels": [0, 10]})
            self.session.set_attr(self.data, ["avatar2level", self.session.avatar_id.decode()], None, gate.PROP_AMAP)

    def tick(self, now):
        if not self.active():
            return
        if self.fell and not self.session.combat.dead and self.chosen:
            self.back()
        self.fell = self.session.combat.dead
        if self.latest is not None and now - self.latest >= ENOUGH:
            self.zero()

    # ---- the count ----
    def another(self):
        """A new one, with nothing in it yet."""
        import gate
        self.count, self.counts = dict(EMPTY), self.counts + 1
        self.started = self.latest = None
        self.hits = self.weak = 0
        self.session.set_attr(self.data, ["damStatistics", self.session.avatar_id.decode(), 0], self.count.copy(), gate.LIST_APPEND + 4)

    def tell(self, **props):
        self.count.update(props)
        for name, value in props.items():
            self.session.set_attr(self.data, ["damStatistics", self.session.avatar_id.decode(), self.counts - 1, name], value)

    def zero(self):
        """Finalize only a nonempty row. Keep history across console resets."""
        if not self.active() or self.latest is None:
            return
        seconds = self.latest - self.started
        total = self.count["totalDamage"]
        dps = total / max(1., seconds)
        self.tell(dps=dps, finishTime=self.count["lastDamTime"])
        self.session.log(f"training: total={total:.3f} seconds={seconds:.3f} dps={dps:.3f} "
                         f"hits={self.hits} weak={self.weak}")
        self.another()

    def dealt(self, amount, how, place, weak=False, target=None):
        """One actual damage event. All dummies share the native player's row."""
        if not self.active() or not math.isfinite(amount) or amount <= 0:
            return
        if target is not None and target not in self.targets and target not in self.balls:
            return
        session, now = self.session, time.monotonic()
        if self.latest is not None and now - self.latest >= ENOUGH:
            self.zero()
        if self.count is None:
            session.set_attr(self.data, ["damStatistics", session.avatar_id.decode()], [], NO_LIST)
            self.another()
        if self.started is None:
            self.started = now
            first = time.time()
            self.tell(lastDamTime=first, startTime=first)
        self.latest = now
        self.hits += 1
        self.weak += int(bool(weak))
        by = "weaponDamage"
        if isinstance(how, int):
            # The final sword is still a Super even when it arrives after
            # the transformation's ReplaceSkills have already been cleared.
            dawn = session.characters.role == "h113" and how in DAWN
            by = "superBilityDamage" if dawn or session.abilities.place(how) == "superAbility" else "baseSkillDamage"
        away = math.dist(place, session.position) if place and session.position else self.count["lastDis"]
        # Keep native time fields as epoch seconds. The effective damage
        # interval uses monotonic time and never includes the 30 s idle tail.
        seconds = now - self.started
        total = self.count["totalDamage"] + amount
        self.tell(lastDamTime=self.count["startTime"] + seconds, lastDamage=amount,
                  lastDis=away, **{by: self.count[by] + amount},
                  dps=total / max(1., seconds), totalDamage=total)

    def hit(self, eid, damage, place):
        """Whether he has hit one of the targets that never break. damage: a function, or None for an ability."""
        if eid not in self.balls:
            return False
        import prologue
        weapon = self.session.ammo.get(self.session.slot, (None, None))[1]
        amount = damage(SOFT) if damage else 0.0
        if 0 < amount < math.inf:
            self.balls[eid] = self.balls[eid] - amount if self.balls[eid] > amount else TARGET["hp"]
            self.session.set_props(eid, {"hp": self.balls[eid]})
            self.session.entity_call("Behavior.ShowDamageHintList", [[eid.decode(), {
                prologue.KEY_HIT_POS: place, prologue.KEY_HIT_WEAK: False, prologue.KEY_HIT_RATIO: 1.0, prologue.KEY_SOURCE_TYPE: 1,
                prologue.KEY_ELEMENT_TYPE: 0, prologue.KEY_IS_KILLED: False}, amount]], eid=self.session.avatar_id)
            self.dealt(amount, weapon, place, target=eid)
        return True


class Handlers:
    """The client's calls about it, for GateSession."""
    def cs_Guild__ReqEnterGuildRange(self, eid, *rest):
        self.training.enter()

    def choose_targets(self, eid, sets, *rest):
        """What he has chosen at the console, and CONFIRM."""
        if eid == self.training.data:
            self.training.choose(sets, *rest[:3])

    def cs_RequestLeaveAoiLevel(self, eid, *rest):
        """The button at the top, and CONFIRM."""
        if eid == self.training.data and self.training.active():
            self.training.back()

    def cs_RequestClearMonster(self, eid, *rest):
        if eid == self.training.data and self.training.active():
            self.training.clear()

    def cs_RequestResetMonster(self, eid, *rest):
        if eid == self.training.data and self.training.active() and self.training.chosen:
            self.training.place(self.training.chosen, self.training.config)


# We have no name for the first one. The names of the others are only in runtime/rpc_names.json if the client had the page loaded
for number, handler in ((1265259860, Handlers.choose_targets), (634729917, Handlers.cs_RequestLeaveAoiLevel),
                        (1667949976, Handlers.cs_RequestClearMonster), (1028432285, Handlers.cs_RequestResetMonster)):
    setattr(Handlers, f"cs_#{number}", handler)
