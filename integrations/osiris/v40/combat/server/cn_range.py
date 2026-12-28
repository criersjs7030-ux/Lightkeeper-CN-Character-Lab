"""Native CN TrainingGround target controls for the isolated V23 profile."""
import math
import time

DEFAULTS = dict(count=1, group=1, level=50, hp=5_000_000, resist=0, immortal=True, still=True)
CAPTAIN = "Common_Fallen_Captain_Rifle_Head"
# Positions of the near set recorded in the CN-compatible TrainingGround.
NEAR = ((-25.5,-10.8,-67.2), (-20.7,-10.8,-69.8), (-26.5,-10.8,-55.9),
        (-27.7,-10.8,-61.6), (-15.1,-10.8,-69.5))
# The far set is an offline estimate, 11.5m along the range radar's 35.53 degree axis.
FAR = tuple((x+6.68,y,z+9.36) for x,y,z in NEAR)


def normalize(sets):
    """Validate a native selection completely before removing a working group."""
    import combat
    if not isinstance(sets,dict) or len(sets)>5:
        raise ValueError("请在控制台选择最多五个敌人")
    prefabs = combat.table("BasePrefab/MonsterPrefab")
    selected, occupied = {}, set()
    for activity,slots in sets.items():
        if type(activity) not in (int,str) or not isinstance(slots,dict) or len(slots)>5:
            raise ValueError("敌人分组无效")
        for spot,kind in slots.items():
            if (type(spot) not in (int,str) or str(spot) not in "0 1 2 3 4".split()
                    or int(spot) in occupied or not isinstance(kind,str) or kind not in prefabs):
                raise ValueError("靶位冲突或缺少怪物数据")
            selected.setdefault(activity,{})[int(spot)]=kind
            occupied.add(int(spot))
    return selected


class Controls:
    def active(self):
        return bool(self.data) and self.session.spaceno == 9982

    def clear(self):
        # Invalidate outstanding skill callbacks even when regenerating the
        # same prefab on the same spot. Never touch non-range enemy groups.
        self.generation += 1
        manager = self.session.enemies
        for group in manager.groups[:]:
            if group.name == "training":
                manager.remove(group)
                manager.groups.remove(group)
        self.targets.clear()
        self.scene = None
        self.zero()

    def choose(self, sets, group=1, level=0, immortal=False):
        if not self.active():
            return
        try:
            selected = normalize(sets)
            if not selected:
                self.clear()
                return
            if (type(group) is not int or group not in (1, 2)
                    or type(level) is not int or not 0 <= level <= 90
                    or type(immortal) is not bool):
                raise ValueError("靶标参数无效")
        except ValueError as exc:
            self.session.entity_call("ShowTips", str(exc), eid=self.session.avatar_id)
            return
        # The console owns range/level/immortality. Non-immortal targets
        # must use the activity's ordinary HP to permit kill-based exercises.
        cfg = dict(DEFAULTS, count=sum(map(len, selected.values())), group=group, level=level,
                   immortal=immortal, hp=DEFAULTS["hp"] if immortal else 0)
        self.place(selected, cfg)

    def place(self, sets, cfg):
        import combat, gate, training
        session=self.session
        if not self.active():
            return
        rules=combat.table("ActivityRuleData")
        spots=NEAR if cfg["group"]==1 else FAR
        self.clear()
        if self.chosen:
            session.entity_call("ShowTips", training.GONE, {"name":session.avatar.get("name","")},eid=session.avatar_id)
        self.chosen, self.config=sets,dict(cfg)
        session.set_props(session.avatar_id,{"aoiLevels":[10,training.OWN]})
        session.entity_call("EnterMonsterAoiLevel",0,eid=session.avatar_id)
        session.set_attr(self.data,["avatar2level",session.avatar_id.decode()],training.OWN,gate.PROP_AMAP)
        to=session.position or training.SPAWN[0]
        for activity, members in sets.items():
            self.scene=rules.get(str(activity),{}).get("combatSceneId") or "default"
            for spot,kind in members.items():
                at=spots[spot]
                yaw=math.atan2(to[0]-at[0],to[2]-at[2])
                group=session.enemies.come("training",[kind],at,yaw,None,{})
                for e in group.members:
                    self.targets.add(e.eid)
        session.log(f"training: placed {len(self.targets)} enemies, {self.config}")

    @property
    def level(self):
        import combat
        if self.config["level"]:
            return self.config["level"]
        scene=combat.table("CombatSceneData").get(self.scene,{})
        fixed=scene.get("level") or [0]
        if not scene.get("dynamicLevel",True) and 0<fixed[0]<=combat.HIGHEST:
            return fixed[0]
        mine=self.session.avatar.get("teamLevel",1)
        return max(scene.get("minMonsterLevel",1),min(scene.get("maxMonsterLevel",combat.HIGHEST),mine))

    def recharge(self):
        """Restore learned skill buttons, never a live transform or earned stacks."""
        import abilities
        s = self.session
        a = s.abilities
        filled = set()
        if (not self.active() or s.combat.dead or a.form or
                s.characters.role=='h113' and getattr(a.osiris,'eye27',None) and a.osiris.eye27.active(time.monotonic())):
            return filled
        slots = a.known.get("Slot_slotData", {})
        for kind, slot in slots.items():
            skill = slot.get("skillID")
            if skill not in a.own:
                continue
            conf = abilities.info(skill)
            if conf.get("FireType") != kind:
                continue
            if kind == 90 and skill == abilities.PASSIVE and s.characters.role == "h113":
                # Slot 90 mirrors the authoritative projection pool. A plain
                # charge() would only fill the display until the next tick.
                hero = a.osiris
                if hero.energy == abilities.INITIAL:
                    hero.sync_slot(kind, hero.energy)
                else:
                    hero.change(abilities.INITIAL, "training", time.monotonic())
            elif kind in (1, 3) or 50 <= kind <= 56 or 70 <= kind <= 75:
                # Melee, untransformed Super and reliquary skills. Exclude
                # weapons, movement, traits 91..93 and mastery stacks 95.
                top = slot.get("maxEnergy", conf.get("maxEnergy"))
                if not top or top <= 0:
                    continue
                slot["curEnergy"] = float(top)
                a.charge(conf, top)
            else:
                continue
            slot["refreshTime"] = time.time()
            filled.add(kind)
        if filled:
            s.entity_call("ShowTips", "TID_Clan_PY_Enery_Full", eid=s.avatar_id)
        return filled
