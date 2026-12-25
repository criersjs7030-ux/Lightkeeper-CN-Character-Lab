"""H209 isolated RPC regressions. No game process, account or network required.

Synthetic, anonymous command sequences match those observed in the PC probe.
Assertions for reconstructed timing and damage are local test rules.
"""
from collections import Counter
from copy import deepcopy
from itertools import count
import os
from pathlib import Path
import tempfile
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

PROFILE = Path(__file__).resolve().parent
for key in tuple(os.environ):
    if key.startswith("DRGATE_"):
        del os.environ[key]
_scratch = tempfile.TemporaryDirectory(prefix="character-test-")
os.environ["DRGATE_DB"] = str(Path(_scratch.name) / "test.json")
sys.path.insert(0, str(PROFILE / "server"))
import gate  # Load the same modules in the same order as the profile server.
import abilities
import characters
import combat
import prologue

HP, FUSION = 100_000., "aw04c01"
ROCKET = "aw15c01"
FIELD, HOST, BURST, SUPER, SHOT = 1028, 1027, 1095, 1704, 1523
SKILLS, SLOTS = "SkillLite_skillData", "Slot_slotData"
SYNC, DETAIL = "BuffLite_syncBuffData", "BuffLite_detailBuffData"


class Arena(prologue.Prologue):
    """Use the actual handlers and capture property changes in memory."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar = b"p", {}
        self.guids, self.in_space, self.people = {b"p": 1, b"m": 2, b"n": 3}, {}, set()
        self.arrived, self.position, self.yaw = True, (0., 0., 0.), 0.
        self.characters, self.sparrow = NS(role="h209"), NS(eid=b"sparrow")
        self.slot = "kinetic"
        self.ammo[self.slot] = ["w", FUSION, 200, 200]
        self.ammo["energy"] = ["r", ROCKET, 200, 200]
        self.equipped = self.ammo
        self.monsters.update({b"m": HP, b"n": HP})
        self.places.update({b"m": [0., 0., 2.], b"n": [1., 0., 3.]})
        self.npcs = {k: NS(eid=k, prefab_id=1, immune=False, pos=v, bursts=False)
                     for k, v in self.places.items()}
        self.enemies = NS(find=self.npcs.get)
        self.bounties = NS(super=0, hit=lambda *args: None)
        self.strikes = NS(counts=Counter(), dealt=lambda *args: None)
        self.relics = NS(level=lambda skill: 1)
        self.ids = count(1, 50)
        self.log = lambda *args: None
        self.combat = combat.Combat(self)
        self.combat.full = dict(hp=500., shield=200.)
        self.combat.life = dict(hp=500., shield=200.)
        # Fix only the base weapon damage. The bonus, hits and HP use server code.
        self.base = 1.
        self.combat.strength = lambda *args, **kwargs: (self.base, False)
        self.props = {eid: {} for eid in self.guids}
        self.hints = Counter()
        self.abilities = abilities.Abilities(self)
        self.set_props(self.avatar_id, self.abilities.first("h209", FUSION))
        self.player = self.props[self.avatar_id]

    def set_attr(self, eid, path, value):
        target = self.props[eid]
        for key in path[:-1]:
            target = target.setdefault(key, {})
        if value is None:
            target.pop(path[-1], None)
        else:
            target[path[-1]] = deepcopy(value)

    def set_props(self, eid, updates):
        self.props[eid].update(deepcopy(updates))

    def entity_call(self, name, *args, **kwargs):
        if name == "Behavior.ShowDamageHintList":
            self.hints.update(eid.encode() for eid, *_ in args[0])

    call = entity_call

    def buff(self, eid, buff_id):
        props = self.props[eid]
        for cid, buff in props.get(SYNC, {}).items():
            if buff["buffID"] == buff_id:
                return props[DETAIL][cid]
        return None

    def rpc(self, *events, owner="p"):
        packet = [[owner, *events[0]], *events[1:]]
        self.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.avatar_id, packet)

    def hit(self, cid, *targets, owner="p", bullet=False):
        hits = [{21: k.decode(), 27: list(self.places[k]), 26: "b21"} for k in targets]
        data = {1: cid, 16: hits}
        if bullet:
            data[71] = 1
        self.rpc((3, data), owner=owner)

    def start(self, skill, *, owner="p"):
        root = next(self.ids)
        self.rpc((1, {1: root, 10: skill, 202: True}), (5, {1: root, 57: 1}), owner=owner)
        return root

    def release(self, root, *, owner="p"):
        self.rpc((5, {1: root, 57: 2}), (5, {1: root, 57: 3}), owner=owner)

    def cast(self, skill, *, owner="p"):
        root = self.start(skill, owner=owner)
        self.release(root, owner=owner)
        return root

    def effect(self, parent, spell, cid, *, owner="p"):
        self.rpc((2, {1: cid, 3: parent, 11: spell, 106: [0., 1., 0.],
                      107: [0., 0., 1.]}), owner=owner)
        return cid

    def field(self, pos=(0., 0., 2.), *, owner="p"):
        root = self.cast(FIELD, owner=owner)
        cid = self.effect(root, 509, root + 2, owner=owner)
        self.land(root, cid, pos, owner=owner)
        return root

    def land(self, root, cid, pos, *, owner="p"):
        self.rpc((23, {203: [[cid, 2075]], 64: [root, owner, FIELD], 59: 66,
                       205: {0: 25, 3: 509, 15: list(pos)}}),
                 (11, {1: cid, 7: list(pos)}), (5, {1: root, 57: 5}), owner=owner)

    def host(self, target=b"m", *, root=None, owner="p"):
        root = self.cast(HOST, owner=owner) if root is None else root
        cid = self.effect(root, 580, root + 2, owner=owner)
        self.hit(cid, target, owner=owner)
        self.rpc((23, {203: [[cid, 4699]], 64: [root, owner, HOST], 59: 19}),
                 (11, {1: cid, 7: self.places[target]}), owner=owner)
        sub = self.effect(cid, 953, cid + 2, owner=owner)
        self.hit(sub, target, owner=owner)
        self.rpc((11, {1: sub}), (5, {1: root, 57: 5}), owner=owner)
        return sub

    def fire(self, target=b"m"):
        root = next(self.ids)
        bullet = 1302 if self.slot == "kinetic" else 2402
        self.rpc((1, {1: root}), (5, {1: root, 57: 3, 210: root}),
                 (2, {1: root + 2, 3: root, 14: bullet}))
        self.hit(root + 2, target, bullet=True)
        return root + 2

    def storm(self, *targets):
        root = self.cast(SHOT)
        cid = self.effect(root, 826, root + 2)
        self.hit(cid, targets[0])
        self.rpc((23, {203: [[cid, 4037]], 64: [root, "p", SHOT], 59: 19}),
                 (11, {1: cid, 7: self.places[targets[0]]}))
        sub = self.effect(cid, 828, cid + 2)
        self.hit(sub, *targets)
        return sub


class TestH209(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        for name in ("time.monotonic", "time.time"):
            clock = patch(name, side_effect=lambda: self.now)
            clock.start()
            self.addCleanup(clock.stop)
        self.s = Arena()
        self.a = self.s.abilities
        self.a.tick(self.now)
        self.advance(1.6)

    def advance(self, seconds):
        end = round(self.now + seconds, 6)
        while self.now < end:
            self.now = min(end, round(self.now + .1, 6))
            self.a.tick(self.now)

    def energy(self):
        return self.s.player[SLOTS][90]["curEnergy"]

    def buttons(self):
        return [self.s.player[SKILLS][skill]["button"] for skill in (FIELD, BURST)]

    def test_profile_and_equipment(self):
        self.assertEqual(Path(gate.TABLES).resolve(), PROFILE / "runtime/tables")
        self.assertIn("h209", characters.everybody())
        self.assertEqual(characters.relic("h209"), "relic209")
        gear = gate.loadout("test", 209)
        self.assertEqual({k: gear["Backpack_weaponData"][uid]["weaponID"]
                          for k, uid in gear["Equip_weaponUid"].items()},
                         {"kinetic": FUSION, "energy": ROCKET})

    def test_native_slots_passive_mastery_and_traits(self):
        slots, skills = self.s.player[SLOTS], self.s.player[SKILLS]
        for slot, skill in {51: HOST, 50: FIELD, 52: BURST, 3: SUPER, 90: 1011,
                            95: 1478, 91: 1024, 92: 1025, 93: 1026}.items():
            self.assertIn(skill, skills)
            self.assertEqual(slots[slot]["skillID"], skill)
        self.assertEqual(self.buttons(), [10, 0])
        self.assertEqual([skills[k]["button"] for k in (HOST, SUPER)], [9, 12])
        self.assertEqual(slots[90]["maxEnergy"], 20)
        self.assertEqual(self.energy(), 0)
        contexts = {skills[k]["cid"] for k in (1011, 1478, 1024, 1025, 1026)}
        self.assertNotIn(0, contexts)
        self.assertEqual(len(contexts), 5)
        self.assertNotIn(1246, skills)
        self.assertNotIn(SHOT, skills)
        for slot, seconds in ((50, 12.), (51, 12.), (3, 70.)):
            data = slots[slot]
            self.assertAlmostEqual(data["useEnergy"] / data["rateData"]["base"]["rate"], seconds)

    def test_host_only_child_spell_begins_bites(self):
        s = self.s
        root = s.cast(HOST)
        parent = s.effect(root, 580, root + 2)
        s.hit(parent, b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        child = s.effect(parent, 953, parent + 2)
        s.hit(child, b"m")
        first = s.monsters.copy()
        self.assertLess(first[b"m"], HP)
        self.assertEqual(first[b"n"], HP)
        self.assertIn(b"m", self.a.sima.hosts)
        self.assertEqual(s.buff(b"m", 1519)["duration"], 12.)
        s.hit(child, b"m")
        self.advance(2.9)
        self.assertEqual(s.monsters, first)
        self.advance(.3)
        self.assertLess(s.monsters[b"m"], first[b"m"])
        self.advance(9.1)
        self.assertNotIn(b"m", self.a.sima.hosts)
        self.assertIsNone(s.buff(b"m", 1519))
        last = s.monsters.copy()
        self.advance(3.2)
        self.assertEqual(s.monsters, last)

    def test_cancel_before_release_keeps_host_available(self):
        s = self.s
        root = s.start(HOST)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        s.host(root=root)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 100.)
        s.host()
        self.assertLess(s.monsters[b"m"], HP)

    def test_immunity_prevents_damage_host_and_pickup(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.host()
        s.base = 300.
        s.fire()
        self.advance(4.)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertNotIn(b"m", self.a.sima.hosts)
        self.assertIsNone(s.buff(b"m", 1519))
        self.assertEqual(self.energy(), 0)

    def test_foreign_events_cannot_cast_or_create_a_zone(self):
        s = self.s
        s.host(owner="other")
        s.field(owner="other")
        s.cast(SUPER, owner="other")
        self.advance(2.)
        self.assertIsNone(self.a.form)
        self.assertIsNone(self.a.sima.zone)
        self.assertFalse(self.a.sima.hosts)
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_independent_cooldowns_and_weapon_swap(self):
        s = self.s
        s.host()
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 0.)
        self.assertEqual(s.player[SLOTS][50]["curEnergy"], 100.)
        self.advance(1.)
        s.field()
        self.assertIsNotNone(self.a.sima.zone)
        self.assertEqual(self.buttons(), [0, 10])
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertEqual(self.buttons(), [0, 10])
        self.assertLess(self.a.known[SLOTS][51]["curEnergy"], 10.)
        before = s.monsters[b"n"]
        s.host(b"n")
        self.assertEqual(s.monsters[b"n"], before)
        s.cast(BURST)
        self.assertIsNone(self.a.sima.zone)
        self.advance(11.1)
        s.host(b"n")
        self.assertIn(b"n", self.a.sima.hosts)
        s.field()
        self.assertIsNone(self.a.sima.zone)
        self.advance(1.)
        s.field()
        self.assertIsNotNone(self.a.sima.zone)

    def test_field_requires_a_real_landing_and_burst_cannot_be_precast(self):
        s = self.s
        s.cast(BURST)
        s.land(300, 302, s.places[b"m"])
        self.assertIsNone(self.a.sima.zone)
        root = s.cast(FIELD)
        cid = s.effect(root, 509, root + 2)
        s.hit(cid, b"m")
        self.assertIsNone(self.a.sima.zone)
        self.assertEqual(set(s.monsters.values()), {HP})
        s.land(root, cid, s.places[b"m"])
        self.assertIsNotNone(self.a.sima.zone)
        self.assertEqual(self.buttons(), [0, 10])

    def test_burst_is_single_use_with_cooldown_starting_on_detonation(self):
        s = self.s
        s.places[b"n"][:] = [40., 0., 0.]
        root = s.field()
        self.assertEqual(self.buttons(), [0, 10])
        self.assertTrue(s.player[SLOTS][50]["stopRecover"])
        self.advance(2.1)
        before = s.monsters[b"m"]
        self.assertLess(before, HP)
        s.cast(BURST)
        self.assertIsNone(self.a.sima.zone)
        self.assertLess(s.monsters[b"m"], before)
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertFalse(s.player[SLOTS][50]["stopRecover"])
        self.assertEqual(self.buttons(), [10, 0])
        self.assertEqual(s.player[SLOTS][50]["curEnergy"], 0.)
        hp = s.monsters.copy()
        s.cast(BURST)
        s.land(root, root + 2, s.places[b"m"])
        self.assertEqual(s.monsters, hp)
        self.assertIsNone(self.a.sima.zone)
        self.advance(11.9)
        s.field()
        self.assertIsNone(self.a.sima.zone)
        self.advance(.3)
        s.field()
        self.assertIsNotNone(self.a.sima.zone)

    def test_field_automatic_detonation_cleans_both_buttons(self):
        s = self.s
        s.field()
        self.advance(7.9)
        before = s.monsters.copy()
        self.assertIsNotNone(self.a.sima.zone)
        self.advance(.3)
        self.assertIsNone(self.a.sima.zone)
        self.assertEqual(self.buttons(), [10, 0])
        self.assertFalse(s.player[SLOTS][50]["stopRecover"])
        self.assertLess(s.monsters[b"m"], before[b"m"])
        hp = s.monsters.copy()
        self.advance(2.)
        self.assertEqual(s.monsters, hp)

    def test_field_never_bypasses_immunity(self):
        s = self.s
        s.npcs[b"n"].immune = True
        s.field()
        self.advance(1.2)
        s.cast(BURST)
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertEqual(s.hints[b"n"], 0)

    def test_host_threshold_pickup_repairs_shield_and_is_not_duplicated(self):
        s = self.s
        s.combat.life["shield"] = 20.
        s.host()
        self.advance(.7)
        old = self.energy()
        shield = s.combat.life["shield"]
        s.base = 150.
        cid = s.fire()
        hp = s.monsters.copy()
        s.hit(cid, b"m", bullet=True)
        self.assertEqual(s.monsters, hp)
        self.advance(.8)
        self.assertEqual(self.energy(), old + 1)
        self.assertEqual(s.combat.life["shield"], shield + 32)
        self.assertEqual(self.a.sima.energy, self.energy())
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertEqual(self.a.known[SLOTS][90]["curEnergy"], self.energy())

    def test_full_shield_converts_pickup_to_damage_absorption(self):
        s = self.s
        s.host()
        s.base = 150.
        s.fire()
        self.advance(.8)
        before = self.a.sima.overshield
        self.assertGreater(before, 0.)
        self.assertIsNotNone(s.buff(b"p", 2919))
        life = s.combat.life.copy()
        s.combat.wound(None, 1., 0)
        self.assertLess(self.a.sima.overshield, before)
        self.assertEqual(s.combat.life, life)

    def test_field_consumes_local_pickups(self):
        s = self.s
        s.field()
        s.host()
        strength = self.a.sima.zone.strength
        s.base = 150.
        s.fire()
        self.advance(.7)
        self.assertGreater(self.a.sima.zone.strength, strength)

    def test_rocket_only_mastery_and_duplicate_bullet(self):
        s = self.s
        s.fire()
        self.assertEqual(HP - s.monsters[b"m"], 1.)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        cid = s.fire(b"n")
        self.advance(.5)
        self.assertGreater(HP - s.monsters[b"n"], 1.)
        before = s.monsters.copy()
        s.hit(cid, b"n", bullet=True)
        self.advance(.5)
        self.assertEqual(s.monsters, before)

    def test_super_is_three_shots_and_restores_normal_slots(self):
        s = self.s
        s.cast(SUPER)
        self.assertEqual(self.a.form["TransformID"], 24)
        self.assertEqual(s.player["SuperAbility_transformID"], 24)
        self.assertEqual(s.player[SLOTS][60]["skillID"], SHOT)
        self.assertEqual(s.player[SLOTS][60]["curEnergy"], 300.)
        self.advance(1.5)
        for remaining in (2, 1, 0):
            before = s.monsters.copy()
            s.storm(b"m", b"n")
            self.assertLess(s.monsters[b"m"], before[b"m"])
            self.assertLess(s.monsters[b"n"], before[b"n"])
            self.assertEqual(self.a.sima.ammo, remaining)
            self.assertEqual(s.player[SLOTS][60]["curEnergy"], remaining * 100.)
            if remaining:
                self.advance(1.2)
        hp = s.monsters.copy()
        s.storm(b"m")
        self.assertEqual(s.monsters, hp)
        self.advance(abilities.EXIT_AFTER + 1.1)
        self.assertIsNone(self.a.form)
        self.assertFalse(self.a.sima.in_super)
        self.assertNotIn(SHOT, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        self.assertEqual(s.player[SLOTS][51]["skillID"], HOST)
        self.assertEqual(s.player[SLOTS][50]["skillID"], FIELD)
        s.cast(SUPER)
        self.assertIsNone(self.a.form)

    def test_super_rejects_shots_outside_form_or_after_manual_exit(self):
        s = self.s
        s.storm(b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        s.cast(SUPER)
        self.advance(1.3)
        s.storm(b"m")
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 24)
        self.assertIsNone(self.a.form)
        self.assertEqual(s.player["SuperAbility_transformID"], 0)
        hp = s.monsters.copy()
        s.storm(b"m")
        self.assertEqual(s.monsters, hp)

    def test_super_projectile_contact_is_not_area_damage(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.2)
        root = s.cast(SHOT)
        cid = s.effect(root, 826, root + 2)
        s.hit(cid, b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        sub = s.effect(cid, 828, root + 4)
        s.hit(sub, b"m", b"n")
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        before = s.monsters.copy()
        s.hit(sub, b"m", b"n")
        self.assertEqual(s.monsters, before)

    def test_in_flight_fragment_hits_last_contact_once_after_exit(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.5)
        parent = s.storm(b"m")
        sub = s.effect(parent, 893, parent + 2)
        hp = s.monsters.copy()
        s.hit(sub, b"m")
        self.advance(.1)
        s.hit(sub, b"n")
        self.assertEqual(s.monsters, hp)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 24)
        terminal = (11, {1: sub, 7: s.places[b"n"]})
        s.rpc(terminal)
        self.assertLess(s.monsters[b"n"], hp[b"n"])
        self.assertEqual(s.monsters[b"m"], hp[b"m"])
        after = s.monsters.copy()
        s.rpc(terminal)
        self.advance(6.2)
        self.assertEqual(s.monsters, after)

    def test_super_timeout_without_shooting(self):
        self.s.cast(SUPER)
        self.advance(15. + abilities.EXIT_AFTER + .2)
        self.assertIsNone(self.a.form)
        self.assertNotIn(SHOT, self.s.player[SKILLS])
        self.assertNotIn(60, self.s.player[SLOTS])

    def test_change_role_clears_field_hosts_and_pending_damage(self):
        s = self.s
        s.host()
        s.field()
        self.assertIsNotNone(self.a.sima.zone)
        self.assertTrue(self.a.sima.hosts)
        s.characters.role = "h308"
        self.a.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.assertIsNone(self.a.sima.zone)
        self.assertFalse(self.a.sima.hosts)
        self.assertTrue({HOST, FIELD, BURST, SUPER, SHOT, 1011, 1478}.isdisjoint(s.player[SKILLS]))
        before = s.monsters.copy()
        s.host()
        self.advance(15.)
        self.assertEqual(s.monsters, before)
        self.assertIsNone(s.buff(b"m", 1519))

    def test_three_host_projectiles_deduplicate_per_target_per_cast(self):
        s = self.s
        root = s.cast(HOST)
        for i, target in enumerate((b"m", b"m", b"n")):
            parent = s.effect(root, 580, root + 2 + 2*i)
            s.hit(parent, target)
            child = s.effect(parent, 953, root + 8 + 2*i)
            s.hit(child, target)
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        self.assertEqual(set(self.a.sima.hosts), {b"m", b"n"})

    def test_ambush_invalid_coordinate_cannot_replace_a_valid_location(self):
        s = self.s
        root = s.cast(FIELD)
        cid = s.effect(root, 509, root + 2)
        s.land(root, cid, [float("nan"), 0., 0.])
        self.assertIsNone(self.a.sima.zone)
        s.land(root, cid, [0., 0., 3.])
        self.assertEqual(tuple(self.a.sima.zone.pos), (0., 0., 3.))
        s.land(root, cid, [35., 0., 40.])
        self.assertEqual(tuple(self.a.sima.zone.pos), (0., 0., 3.))

    def test_rocket_mastery_throttle_and_rearm(self):
        s = self.s
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        s.fire(b"m")
        self.assertGreater(HP - s.monsters[b"m"], 1.)
        s.fire(b"n")
        self.assertEqual(HP - s.monsters[b"n"], 1.)
        self.advance(.4)
        s.fire(b"n")
        self.assertGreater(HP - s.monsters[b"n"], 2.)

    def test_super_cancelled_charge_preserves_three_shots(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        root = s.start(SHOT)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        parent = s.effect(root, 826, root + 2)
        s.hit(s.effect(parent, 828, root + 4), b"m")
        self.assertEqual(self.a.sima.ammo, 3)
        self.assertEqual(s.player[SLOTS][60]["curEnergy"], 300.)
        self.assertEqual(s.monsters[b"m"], HP)

    def test_immunity_before_delayed_fragment_resolution(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        parent = s.storm(b"m")
        sub = s.effect(parent, 893, parent + 2)
        s.hit(sub, b"n")
        s.npcs[b"n"].immune = True
        s.rpc((11, {1: sub, 7: s.places[b"n"]}))
        self.assertEqual(s.monsters[b"n"], HP)
        s.npcs[b"n"].immune = False
        s.rpc((11, {1: sub, 7: s.places[b"n"]}))
        self.assertEqual(s.monsters[b"n"], HP)

    def test_distant_light_shard_auto_collects_at_ten_seconds(self):
        s = self.s
        s.places[b"m"][:] = [0., 0., 20.]
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        s.fire()
        self.assertEqual(len(self.a.sima.drops), 1)
        self.advance(9.9)
        self.assertEqual(self.energy(), 0)
        self.advance(.2)
        self.assertEqual(self.energy(), 1)
        self.assertFalse(self.a.sima.drops)

    def test_pickup_cap_and_overshield_expiry(self):
        s = self.s
        s.host()
        s.base = 4500.
        s.fire()
        self.assertEqual(len(self.a.sima.drops), 20)
        self.advance(.5)
        self.assertEqual(self.energy(), 20)
        self.assertEqual(self.a.sima.overshield, 20 * 32.)
        self.assertIsNotNone(s.buff(b"p", 2626))
        s.npcs[b"m"].immune = True
        self.advance(10.1)
        self.assertEqual(self.a.sima.overshield, 0.)
        self.assertEqual(self.energy(), 0)
        self.assertIsNone(s.buff(b"p", 2626))
        self.assertIsNone(s.buff(b"p", 2919))

    def test_shard_pickup_splits_between_normal_and_extra_shields(self):
        s = self.s
        s.combat.life["shield"] = 188.
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        s.fire()
        self.advance(.5)
        self.assertEqual(s.combat.life["shield"], 200.)
        self.assertEqual(self.a.sima.overshield, 20.)
        s.combat.wound(None, 30. / combat.SHIELD_RATE, 0)
        self.assertEqual(s.combat.life["shield"], 190.)
        self.assertEqual(self.a.sima.overshield, 0.)
        self.assertEqual(self.energy(), 1)
        self.assertIsNone(s.buff(b"p", 2919))
        self.assertIsNotNone(s.buff(b"p", 1536))
        self.advance(10.)
        self.assertEqual(self.energy(), 0)

    def test_more_ambush_food_increases_radius_and_burst(self):
        s = self.s
        s.places[b"n"][:] = [5.3, 0., 2.]
        s.field()
        s.host()
        s.base = 1500.
        s.fire()
        self.advance(.2)
        self.assertEqual(self.a.sima.zone.strength, 10)
        self.assertEqual(self.energy(), 0)
        s.cast(BURST)
        charged = HP - s.monsters[b"n"]
        self.assertGreater(charged, 0.)
        self.assertEqual(self.energy(), 10)
        control = Arena()
        control.field()
        control.cast(BURST)
        self.assertLess(HP - control.monsters[b"m"], charged)
        control = Arena()
        control.places[b"n"][:] = s.places[b"n"]
        control.field()
        control.cast(BURST)
        self.assertEqual(control.monsters[b"n"], HP)

    def test_ambush_only_heals_inside_zone(self):
        s = self.s
        s.combat.life["hp"] = 100.
        s.field()
        self.advance(1.1)
        healed = s.combat.life["hp"]
        self.assertGreater(healed, 100.)
        s.position = (0., 0., 45.)
        self.advance(1.2)
        self.assertEqual(s.combat.life["hp"], healed)

    def test_death_flushes_pending_fragments_shards_and_hosts(self):
        s = self.s
        s.host()
        s.cast(SUPER)
        self.advance(1.5)
        parent = s.storm(b"m")
        sub = s.effect(parent, 893, parent + 2)
        s.hit(sub, b"n")
        self.assertTrue(self.a.sima.drops)
        s.combat.dead = True
        self.advance(.1)
        self.assertFalse(self.a.sima.drops)
        self.assertFalse(self.a.sima.hosts)
        self.assertFalse(self.a.sima.in_super)
        self.assertFalse(self.a.sima.effects)
        hp = s.monsters.copy()
        s.rpc((11, {1: sub, 7: s.places[b"n"]}))
        self.advance(3.5)
        self.assertEqual(s.monsters, hp)

    def test_regular_shards_refresh_duration_then_expire_without_overflow(self):
        s = self.s
        s.combat.life["shield"] = 10.
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        s.fire()
        self.advance(.5)
        self.assertEqual(self.energy(), 1)
        self.assertEqual(self.a.sima.overshield, 0.)
        self.advance(7.)
        s.fire()
        self.advance(.5)
        self.assertEqual(self.energy(), 2)
        shield = s.combat.life["shield"]
        self.assertEqual(shield, 74.)
        self.advance(9.7)
        self.assertIsNotNone(s.buff(b"p", 1536))
        self.assertEqual(self.energy(), 2)
        self.advance(.4)
        self.assertIsNone(s.buff(b"p", 1536))
        self.assertEqual(self.energy(), 0)
        self.assertEqual(self.a.known[SLOTS][90]["curEnergy"], 0.)
        self.assertEqual(s.combat.life["shield"], shield)

    def test_death_and_transition_restore_base_field_button_and_energy(self):
        for departure in ("death", "transition"):
            with self.subTest(departure=departure):
                s = Arena()
                s.abilities.tick(self.now)
                s.cs_Weapon__OnSetWeapon(b"p", "energy")
                s.fire()
                self.now += .5
                s.abilities.tick(self.now)
                self.assertEqual(s.player[SLOTS][90]["curEnergy"], 1.)
                s.field()
                self.assertEqual(s.player[SKILLS][BURST]["button"], 10)
                self.assertTrue(s.player[SLOTS][50]["stopRecover"])
                if departure == "death":
                    s.combat.dead = True
                else:
                    s.arrived = False
                self.now += .1
                s.abilities.tick(self.now)
                s.combat.dead, s.arrived = False, True
                self.now += .1
                s.abilities.tick(self.now)
                self.assertIsNone(s.abilities.sima.zone)
                self.assertFalse(s.abilities.sima.cds)
                for data in (s.abilities.known, s.player):
                    self.assertEqual(data[SKILLS][BURST]["button"], 0)
                    self.assertEqual(data[SKILLS][FIELD]["button"], 10)
                    self.assertFalse(data[SLOTS][50]["stopRecover"])
                    self.assertEqual(data[SLOTS][90]["curEnergy"], 0.)
                    self.assertEqual(data[SLOTS][50]["curEnergy"], 100.)
                s.field()
                self.assertIsNotNone(s.abilities.sima.zone)


if __name__ == "__main__":
    unittest.main()
