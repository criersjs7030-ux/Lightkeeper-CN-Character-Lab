"""Offline RPC tests for the local H314 profile. Run with python -I -B.

Q, V, bow and Super use simplified, anonymous events observed on the CN client.
Extra armor events test a local rule. No game or saved avatar is required.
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

HP, BOW = 100_000., "aw11c01"
SKILLS, SLOTS = "SkillLite_skillData", "Slot_slotData"
SYNC, DETAIL = "BuffLite_syncBuffData", "BuffLite_detailBuffData"


class Arena(prologue.Prologue):
    """Use the actual handlers and capture property changes in memory."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar = b"p", {}
        self.guids, self.in_space, self.people = {b"p": 1, b"m": 2, b"n": 3}, {}, set()
        self.arrived, self.position, self.yaw = True, (0., 0., 0.), 0.
        self.characters, self.sparrow = NS(role="h314"), NS(eid=b"sparrow")
        self.slot = "kinetic"
        self.ammo[self.slot] = ["w", BOW, 200, 200]
        self.monsters.update({b"m": HP, b"n": HP})
        self.places.update({b"m": [0., 0., 2.], b"n": [1., 0., 3.]})
        self.npcs = {k: NS(eid=k, prefab_id=1, immune=False, pos=v, bursts=False)
                     for k, v in self.places.items()}
        self.enemies = NS(find=self.npcs.get)
        self.bounties = NS(super=0, hit=lambda *args: None)
        self.strikes = NS(counts=Counter(), dealt=lambda *args: None)
        self.relics = NS(level=lambda skill: 1)
        self.ids = count(1, 10)
        self.log = lambda *args: None
        self.combat = combat.Combat(self)
        self.combat.full = dict(hp=500., shield=200.)
        self.combat.life = dict(hp=500., shield=200.)
        # Fix only the base weapon damage. The bonus, hits and HP use server code.
        self.combat.strength = lambda *args, **kwargs: (1., False)
        self.props = {eid: {} for eid in self.guids}
        self.hints = Counter()
        self.abilities = abilities.Abilities(self)
        self.set_props(self.avatar_id, self.abilities.first("h314", BOW))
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
        events = [(1, {1: root, 10: skill, 202: True})]
        if skill == 1221:
            events.append((2, {1: root + 2, 3: root, 11: 709}))
        self.rpc(*events, (5, {1: root, 57: 1}), owner=owner)
        return root

    def release(self, root, *, owner="p"):
        self.rpc((5, {1: root, 57: 2}), (5, {1: root, 57: 3}), owner=owner)

    def cast(self, skill, *, owner="p"):
        root = self.start(skill, owner=owner)
        self.release(root, owner=owner)
        return root

    def arrow(self, root, *, stage=0, owner="p"):
        self.rpc((23, {203: [[root, 3521]], 205: {5: {"prepareStage": stage}}}),
                 (11, {1: root + 2}), (2, {1: root + 4, 3: root, 11: 691,
                 106: [0., 1., 0.], 107: [0., 0., 1.]}), owner=owner)
        return root + 4

    def bow(self, target):
        root = self.start(100002)
        self.rpc((5, {1: root, 57: 3, 118: .17, 210: root}),
                 (2, {1: root + 2, 3: root, 14: 2001}))
        self.hit(root + 2, target, bullet=True)
        return root + 2

    def super_arrow(self):
        root = self.cast(1198)
        self.rpc((2, {1: root + 2, 3: root, 11: 698}))
        return root + 2


class TestH314(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        clock = patch("time.monotonic", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.s = Arena()
        self.s.abilities.tick(self.now)

    def advance(self, seconds):
        end = round(self.now + seconds, 6)
        while self.now < end:
            self.now = min(end, round(self.now + .1, 6))
            self.s.abilities.tick(self.now)

    def energy(self):
        return self.s.player[SLOTS][90]["curEnergy"]

    def test_profile_and_initial_equipment(self):
        self.assertEqual(Path(gate.TABLES).resolve(), PROFILE / "runtime/tables")
        self.assertIn("h314", characters.everybody())
        self.assertEqual(characters.relic("h314"), "relic314")
        gear = gate.loadout("test", 314)
        self.assertEqual({k: gear["Backpack_weaponData"][uid]["weaponID"]
                          for k, uid in gear["Equip_weaponUid"].items()},
                         {"kinetic": BOW, "energy": "aw10c01"})

    def test_both_armor_variants_passive_mastery_and_traits(self):
        slots, skills = self.s.player[SLOTS], self.s.player[SKILLS]
        for slot, skill in {51: 1221, 50: 1222, 52: 1243, 3: 1223, 90: 1206,
                            95: 1867, 91: 1218, 92: 1219, 93: 1220}.items():
            self.assertIn(skill, skills)
            self.assertEqual(slots[slot]["skillID"], skill)
        self.assertEqual([skills[k]["button"] for k in (1221, 1222, 1223)], [10, 9, 12])
        self.assertEqual(slots[90]["maxEnergy"], 400)
        self.assertNotIn(1198, skills)

    def test_q_windup_cannot_hurt_or_mark(self):
        s = self.s
        root = s.start(1221)
        s.hit(root + 2, b"m")
        self.advance(.7)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 1871))

    def test_q_cancel_before_release_discards_late_arrow_and_keeps_charge(self):
        s = self.s
        root = s.start(1221)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        s.hit(s.arrow(root), b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], s.player[SLOTS][51]["maxEnergy"])
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.assertLess(s.monsters[b"m"], HP)

    def test_q_reported_charge_stage_changes_damage(self):
        def dealt(stage):
            arena = Arena()
            arena.hit(arena.arrow(arena.cast(1221), stage=stage), b"m")
            return HP - arena.monsters[b"m"]
        self.assertGreater(dealt(1), dealt(0))

    def test_one_q_can_hit_two_targets_each_once(self):
        s = self.s
        root = s.start(1221)
        self.advance(.7)
        s.release(root)
        cid = s.arrow(root)
        s.hit(cid, b"m")
        self.advance(.1)
        s.hit(cid, b"n")
        before = s.monsters.copy()
        s.hit(cid, b"m", b"n")
        self.assertEqual(s.monsters, before)
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        for target in before:
            self.assertLess(before[target], HP)
            self.assertEqual(s.buff(target, 1871)["duration"], 10)
        self.advance(9.8)
        self.assertIsNotNone(s.buff(b"m", 1871))
        self.advance(.4)
        for target in before:
            self.assertIsNone(s.buff(target, 1871))

    def test_mark_adds_bow_damage_and_passive_energy(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.advance(1.)
        hp, energy = s.monsters[b"m"], self.energy()
        cid = s.bow(b"m")
        self.advance(.2)
        self.assertGreater(hp - s.monsters[b"m"], 1.)
        self.assertGreater(self.energy(), energy)
        state = s.monsters.copy(), self.energy()
        s.hit(cid, b"m", bullet=True)
        self.assertEqual((s.monsters, self.energy()), state)

    def test_only_marked_target_triggers_mastery(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.advance(1.)
        s.bow(b"n")
        self.assertEqual(HP - s.monsters[b"n"], 1.)
        self.assertIsNone(s.buff(b"p", 1894))

    def test_expired_mark_has_no_bonus(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.advance(10.2)
        hp = s.monsters[b"m"]
        s.bow(b"m")
        self.assertAlmostEqual(hp - s.monsters[b"m"], 1.)

    def test_v_guard_buff_and_base_cooldown(self):
        s = self.s
        slot = s.player[SLOTS][50]
        self.assertAlmostEqual(slot["useEnergy"] / slot["rateData"]["base"]["rate"], 12.)
        normal = s.abilities.guard
        s.cast(1222)
        self.assertLess(s.abilities.guard, normal)
        self.assertEqual(s.buff(b"p", 1862)["duration"], 3.)
        self.advance(2.9)
        self.assertLess(s.abilities.guard, normal)
        self.advance(.3)
        self.assertEqual(s.abilities.guard, normal)
        self.assertIsNone(s.buff(b"p", 1862))

    def test_one_marked_bow_hit_grants_one_extra_v(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.advance(1.)
        s.bow(b"m")
        self.advance(.5)
        self.assertEqual(s.buff(b"p", 1894)["duration"], 12.)
        s.cast(1222)
        self.assertLess(s.abilities.guard, 1.)
        self.advance(3.2)
        self.assertEqual(s.abilities.guard, 1.)
        self.assertEqual(s.player[SKILLS][1243]["button"], 9)
        self.assertEqual(s.player[SKILLS][1222]["button"], 0)
        s.cast(1243)
        self.assertLess(s.abilities.guard, 1.)
        self.advance(3.2)
        self.assertEqual(s.player[SKILLS][1243]["button"], 0)
        self.assertEqual(s.player[SKILLS][1222]["button"], 9)
        s.cast(1243)
        self.assertEqual(s.abilities.guard, 1.)

    def test_unused_reserve_expires_while_base_armor_is_recharging(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.advance(1.)
        s.bow(b"m")
        self.advance(6.)
        s.cast(1222)
        self.advance(4.)
        self.assertEqual(s.player[SKILLS][1243]["button"], 9)
        self.advance(2.3)
        self.assertIsNone(s.buff(b"p", 1894))
        self.assertEqual(s.player[SKILLS][1243]["button"], 0)
        self.assertEqual(s.player[SKILLS][1222]["button"], 9)
        s.cast(1243)
        self.assertEqual(s.abilities.guard, 1.)

    def test_no_free_second_charge_without_marked_bow_hit(self):
        s = self.s
        s.cast(1222)
        self.advance(3.2)
        s.cast(1243)
        self.assertEqual(s.abilities.guard, 1.)

    def test_foreign_cast_and_hits_are_ignored(self):
        s = self.s
        s.cast(1222, owner="other")
        s.cast(1223, owner="other")
        self.assertEqual(s.abilities.guard, 1.)
        self.assertIsNone(s.abilities.form)
        cid = s.arrow(s.cast(1221))
        s.hit(cid, b"m", owner="other")
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 1871))

    def test_immune_target_takes_no_damage_or_mark(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.hit(s.arrow(s.cast(1221)), b"m")
        energy = self.energy()
        s.bow(b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 1871))
        self.assertEqual(self.energy(), energy)

    def test_super_arrow_and_manual_exit(self):
        s = self.s
        s.cast(1223)
        self.assertEqual(s.abilities.form["TransformID"], 19)
        self.assertEqual(s.player["SuperAbility_transformID"], 19)
        self.assertEqual(s.player[SLOTS][60]["skillID"], 1198)
        cid = s.super_arrow()
        s.hit(cid, b"m")
        self.assertLess(s.monsters[b"m"], HP)
        hp = s.monsters.copy()
        s.hit(cid, b"m")
        self.assertEqual(s.monsters, hp)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 19)
        self.assertIsNone(s.abilities.form)
        self.assertEqual(s.player["SuperAbility_transformID"], 0)
        self.assertNotIn(1198, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        s.hit(cid, b"n")
        s.hit(s.super_arrow(), b"n")
        self.advance(1.)
        self.assertEqual(s.monsters, hp)

    def test_super_pierces_two_targets_and_terminal_effect_does_not_rehit(self):
        s = self.s
        s.cast(1223)
        self.advance(2.)
        root = s.start(1198)
        self.advance(.7)
        s.release(root)
        cid = root + 2
        s.rpc((2, {1: cid, 3: root, 11: 698, 106: [0., 1., 0.], 107: [0., 0., 1.]}))
        s.hit(cid, b"m")
        s.hit(cid, b"n")
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        hp = s.monsters.copy()
        s.rpc((11, {1: cid}), (2, {1: cid + 2, 3: cid, 11: 700, 21: "m"}),
              (11, {1: cid + 2}))
        s.hit(cid + 2, b"m")  # Even an additional hit report must not charge it twice.
        self.advance(.5)
        self.assertEqual(s.monsters, hp)

    def test_super_timeout_removes_shot_and_restores_normal_slots(self):
        s = self.s
        s.cast(1223)
        self.advance(s.abilities.form["keepEnergy"] + abilities.EXIT_AFTER + .2)
        self.assertIsNone(s.abilities.form)
        self.assertNotIn(1198, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        self.assertEqual(s.player[SLOTS][51]["skillID"], 1221)
        self.assertEqual(s.player[SLOTS][50]["skillID"], 1222)

    def test_native_1243_first_then_base_1222(self):
        s = self.s
        s.hit(s.arrow(s.cast(1221)), b"m")
        s.bow(b"m")
        self.assertEqual(s.player[SKILLS][1243]["button"], 9)
        s.cast(1243)
        self.assertIsNotNone(s.buff(b"p", 1862))
        self.assertIsNone(s.buff(b"p", 1894))
        self.assertEqual(s.player[SKILLS][1222]["button"], 9)
        self.assertEqual(s.player[SLOTS][50]["curEnergy"], 100.)
        self.assertEqual(s.player[SLOTS][52]["curEnergy"], 0.)
        self.advance(1.)
        s.bow(b"m")
        self.assertIsNone(s.buff(b"p", 1894))
        s.cast(1222)
        self.assertEqual(s.player[SLOTS][50]["curEnergy"], 0.)
        self.assertLess(s.abilities.guard, .70)
        self.advance(3.2)
        self.assertEqual(s.abilities.guard, 1.)
        self.assertIsNone(s.buff(b"p", 1862))
        s.cast(1222)
        self.assertEqual(s.abilities.guard, 1.)

    def test_armor_reduces_actual_shield_loss(self):
        def cost(with_armor):
            s = Arena()
            if with_armor:
                s.cast(1222)
            start = s.combat.life["shield"]
            s.combat.wound(None, 10., 0)
            return start - s.combat.life["shield"]
        self.assertGreater(cost(False), 0.)
        self.assertAlmostEqual(cost(True), .70 * cost(False))

    def test_mastery_separate_damage_and_full_passive_spent_once(self):
        s = self.s
        s.combat.life["hp"] = 200.
        s.hit(s.arrow(s.cast(1221)), b"m", b"n")
        self.assertEqual(self.energy(), 200)
        for _ in range(2):
            before = s.monsters[b"m"]
            s.bow(b"m")
            self.assertEqual(before - s.monsters[b"m"], 76.)
        self.assertEqual(self.energy(), 400)
        before = s.monsters[b"m"]
        cid = s.bow(b"m")
        self.assertEqual(before - s.monsters[b"m"], 226.)
        self.assertEqual(self.energy(), 0)
        self.assertEqual(s.combat.life["hp"], 250.)
        after = s.monsters[b"m"]
        s.hit(cid, b"m", bullet=True)
        self.assertEqual(s.monsters[b"m"], after)
        self.assertEqual(s.combat.life["hp"], 250.)

    def test_swapping_weapon_keeps_energy_and_armor_cooldown(self):
        s = self.s
        s.cast(1222)
        s.bow(b"m")
        energy = self.energy()
        self.advance(1.)
        s.abilities.hold("aw10c01")
        self.assertEqual(s.abilities.known[SLOTS][90]["curEnergy"], energy)
        self.assertLess(s.abilities.known[SLOTS][50]["curEnergy"], 10.)
        self.advance(3.)
        s.abilities.hold(BOW)
        s.cast(1222)
        self.assertEqual(s.abilities.guard, 1.)

    def test_charged_super_and_quick_shot(self):
        s = self.s
        s.cast(1223)
        s.hit(s.super_arrow(), b"m")
        hp = s.monsters[b"m"]
        root = s.start(1198)
        self.advance(1.4)
        s.release(root)
        s.rpc((2, {1: root + 2, 3: root, 11: 698}))
        s.hit(root + 2, b"m")
        self.assertGreater(hp - s.monsters[b"m"], HP - hp)

    def test_switch_to_wolf_drops_armor_and_h314_skills(self):
        s = self.s
        s.cast(1222)
        self.assertLess(s.abilities.guard, 1.)
        s.characters.role = "h308"
        s.abilities.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.assertEqual(s.abilities.guard, 1.)
        self.assertTrue({1221, 1222, 1243, 1223, 1206, 1867}.isdisjoint(s.player[SKILLS]))
        s.hit(s.arrow(s.cast(1221)), b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 1871))


if __name__ == "__main__":
    unittest.main()
