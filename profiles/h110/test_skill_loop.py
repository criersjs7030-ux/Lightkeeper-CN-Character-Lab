"""H110 isolated RPC regressions. No game process, account or network required.

Synthetic, anonymous command sequences match those observed in the PC probe.
Assertions for reconstructed timing and damage are local test rules.
"""
from collections import Counter
from copy import deepcopy
from itertools import count
import os
from pathlib import Path
import sys
import tempfile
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
SNIPER = "aw10c01"
ORB, BAIT, SUPER, BEAM = 448, 451, 493, 521
PASSIVE, MASTERY, TRAIT = 447, 453, 462
SKILLS, SLOTS = "SkillLite_skillData", "Slot_slotData"
SYNC, DETAIL = "BuffLite_syncBuffData", "BuffLite_detailBuffData"


class Arena(prologue.Prologue):
    """Use the actual handlers and capture property changes in memory."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar, self.space_id = b"p", {}, "arena"
        self.guids, self.in_space, self.people = {b"p": 1, b"m": 2, b"n": 3}, {}, set()
        self.arrived, self.position, self.yaw = True, (0., 0., 0.), 0.
        self.characters, self.sparrow = NS(role="h110"), NS(eid=b"sparrow")
        self.slot = "kinetic"
        self.ammo[self.slot] = ["w", BOW, 200, 200]
        self.ammo["energy"] = ["r", SNIPER, 200, 200]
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
        self.base, self.weak = 1., False
        self.combat.strength = lambda *args, **kwargs: (self.base, self.weak)
        self.props = {eid: {} for eid in self.guids}
        self.hints = Counter()
        self.abilities = abilities.Abilities(self)
        self.set_props(self.avatar_id, self.abilities.first("h110", BOW))
        self.player = self.props[self.avatar_id]

    def set_attr(self, eid, path, value):
        target = self.props.setdefault(eid, {})
        for key in path[:-1]:
            target = target.setdefault(key, {})
        if value is None:
            target.pop(path[-1], None)
        else:
            target[path[-1]] = deepcopy(value)

    def set_props(self, eid, updates):
        self.props.setdefault(eid, {}).update(deepcopy(updates))

    def entity_call(self, name, *args, **kwargs):
        if name == "Behavior.ShowDamageHintList":
            self.hints.update(eid.encode() for eid, *_ in args[0])

    call = entity_call
    create_in_space = gate.GateSession.create_in_space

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
        if skill == BAIT:
            events.append((2, {1: root + 2, 3: root, 11: 326, 202: True}))
        self.rpc(*events, (5, {1: root, 57: 1}), owner=owner)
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

    def orb(self, target=b"m", *, root=None, owner="p"):
        root = self.cast(ORB, owner=owner) if root is None else root
        cid = self.effect(root, 310, root + 2, owner=owner)
        if target:
            self.hit(cid, target, owner=owner)
            self.rpc((23, {203: [[cid, 1176]], 64: [root, owner, ORB], 59: 19,
                           205: {9: {"ownerID": target.decode(), "pos": self.places[target],
                                     "hitName": "b21"}}}), owner=owner)
            sub = self.effect(cid, 309, cid + 2, owner=owner)
            self.hit(sub, target, owner=owner)
            self.rpc((11, {1: sub}), owner=owner)
        self.rpc((5, {1: root, 57: 5}), (11, {1: cid}), owner=owner)
        return cid

    def prepare(self, root, skill, seconds, positions=None, *, owner="p"):
        bait = skill == BAIT
        if bait:
            name = "baitPosList"
            value = positions if positions is not None else [[0., .5, 0.]] * 3
        else:
            name, value = "curEnergyRateClient", 0.
        self.rpc((5, {1: root, 57: 2}),
                 (23, {203: [[root, 1602 if bait else 1538]], 64: [root, owner, skill],
                       59: 15, 205: {4: skill, 5: {"holdTime": seconds}}}),
                 (23, {203: [[root, 1603 if bait else 1543]], 64: [root, owner, skill],
                       59: 121, 205: {17: name, 18: value}}), owner=owner)
        if bait:
            self.rpc((11, {1: root + 2}), owner=owner)

    def bait(self, positions=None, *, owner="p"):
        root = self.start(BAIT, owner=owner)
        self.prepare(root, BAIT, .23, positions, owner=owner)
        self.rpc((5, {1: root, 57: 3}), (5, {1: root, 57: 5}), owner=owner)
        return root

    def beam(self, *targets, seconds=1.2, owner="p"):
        root = self.start(BEAM, owner=owner)
        self.prepare(root, BEAM, seconds, owner=owner)
        self.rpc((5, {1: root, 57: 3}), (2, {1: root + 2, 3: root, 11: 314}),
                 (22, {1: root + 2, 67: {"Event": "UpdateLaserDirectionInfo",
                       "Data": {84: [[0., 1., 0.], [0., 1., 10.]],
                                85: [target.decode() for target in targets]}}}), owner=owner)
        if targets:
            self.hit(root + 2, *targets, owner=owner)
        self.rpc((5, {1: root, 57: 5}), (11, {1: root + 2}), owner=owner)
        return root + 2

    def fire(self, target=b"m"):
        bow = self.slot == "kinetic"
        root = self.start(100002 if bow else 100001)
        self.rpc((5, {1: root, 57: 3, 210: root, 118: .17}),
                 (2, {1: root + 2, 3: root, 14: 2001 if bow else 1903}))
        self.hit(root + 2, target, bullet=True)
        return root + 2


class TestH110(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        for name in ("time.monotonic", "time.time"):
            clock = patch(name, side_effect=lambda: self.now)
            clock.start()
            self.addCleanup(clock.stop)
        self.s = Arena()
        self.a = self.s.abilities
        self.c = self.a.crystal
        self.a.tick(self.now)
        self.advance(1.6)

    def advance(self, seconds):
        end = round(self.now + seconds, 6)
        while self.now < end:
            self.now = min(end, round(self.now + .1, 6))
            self.a.tick(self.now)

    def energy(self):
        return self.c.orbs(self.now)

    def test_profile_and_equipment(self):
        self.assertEqual(Path(gate.TABLES).resolve(), PROFILE / "runtime/tables")
        self.assertIn("h110", characters.everybody())
        self.assertEqual(characters.relic("h110"), "relic110")
        gear = gate.loadout("test", 110)
        self.assertEqual({k: gear["Backpack_weaponData"][uid]["weaponID"]
                          for k, uid in gear["Equip_weaponUid"].items()},
                         {"kinetic": BOW, "energy": SNIPER})

    def test_slots_and_recharge_rates(self):
        slots, skills = self.s.player[SLOTS], self.s.player[SKILLS]
        for slot, skill in {50: ORB, 51: BAIT, 3: SUPER, 90: PASSIVE, 95: MASTERY,
                            92: TRAIT, 0: 100002}.items():
            self.assertIn(skill, skills)
            self.assertEqual(slots[slot]["skillID"], skill)
        self.assertEqual([skills[k]["button"] for k in (ORB, BAIT, SUPER)], [9, 10, 12])
        contexts = {skills[k]["cid"] for k in (PASSIVE, MASTERY, TRAIT)}
        self.assertNotIn(0, contexts)
        self.assertEqual(len(contexts), 3)
        self.assertEqual(slots[50]["maxEnergy"], 300.)
        self.assertEqual(self.energy(), 300.)
        self.assertNotIn(BEAM, skills)
        for slot, seconds in ((50, 14.), (51, 18.), (3, 130.)):
            data = slots[slot]
            self.assertAlmostEqual(data["useEnergy"] / data["rateData"]["base"]["rate"], seconds)

    def test_traits_without_fire_type_never_replace_weapon_slot(self):
        s = self.s
        for slot, key in (("energy", 100001), ("kinetic", 100002)):
            s.cs_Weapon__OnSetWeapon(b"p", slot)
            for state in (s.player, self.a.known):
                self.assertEqual(state[SLOTS][0]["skillID"], key)
            before = s.monsters[b"m"]
            s.fire()
            self.assertLess(s.monsters[b"m"], before)

    def test_orb_primary_and_splash_only_charge_one_hit_on_same_target(self):
        s = self.s
        cid = s.orb()
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertEqual(s.hints, {b"m": 1})
        self.assertTrue(self.c.has(b"m", 671, self.now))
        self.assertEqual(s.buff(b"m", 671)["duration"], 10.)
        before = s.monsters.copy()
        s.hit(cid, b"m")
        s.hit(cid + 2, b"m")
        self.assertEqual(s.monsters, before)
        self.advance(9.8)
        self.assertIsNotNone(s.buff(b"m", 671))
        self.advance(.4)
        self.assertIsNone(s.buff(b"m", 671))

    def test_orb_miss_spends_charge_without_targeting_nearby_enemies(self):
        self.s.orb(None)
        self.assertAlmostEqual(self.energy(), 200.)
        self.assertEqual(set(self.s.monsters.values()), {HP})
        self.assertIsNone(self.s.buff(b"m", 671))

    def test_cancelled_orb_rejects_late_effect(self):
        s = self.s
        root = s.start(ORB)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        s.orb(root=root)
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertEqual(self.energy(), 300.)
        s.orb()
        self.assertLess(s.monsters[b"m"], HP)

    def test_orb_releases_only_once_and_caps_at_three(self):
        s = self.s
        root = s.cast(ORB)
        s.release(root)
        self.assertAlmostEqual(self.energy(), 200.)
        for value in (100., 0.):
            s.orb()
            self.assertAlmostEqual(self.energy(), value)
            self.assertAlmostEqual(s.player[SLOTS][50]["curEnergy"], value)
        hp = s.monsters.copy()
        s.orb()
        self.assertEqual(s.monsters, hp)
        self.advance(13.9)
        s.orb()
        self.assertEqual(s.monsters, hp)
        self.advance(.2)
        s.orb()
        self.assertLess(s.monsters[b"m"], hp[b"m"])
        self.assertAlmostEqual(self.energy(), .1 * 300. / 42.)
        self.advance(45.)
        self.assertEqual(self.energy(), 300.)

    def test_orb_immunity_prevents_mark_and_weapon_bonus(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.orb()
        s.fire()
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 671))
        self.assertEqual(self.c.stacks, 0)
        self.assertAlmostEqual(self.energy(), 200.)

    def test_foreign_owner_cannot_cast_or_cause_hits(self):
        s = self.s
        s.orb(owner="other")
        s.bait(owner="other")
        s.cast(SUPER, owner="other")
        self.advance(1.)
        self.assertIsNone(self.a.form)
        self.assertFalse(self.c.traps)
        self.assertEqual(self.energy(), 300.)
        self.assertEqual(set(s.monsters.values()), {HP})
        root = s.cast(ORB)
        cid = s.effect(root, 310, root + 2)
        s.hit(cid, b"m", owner="other")
        self.assertEqual(s.monsters[b"m"], HP)

    def test_independent_cooldowns_and_weapon_swap(self):
        s = self.s
        for _ in range(3):
            s.orb(None)
        self.assertEqual(self.energy(), 0.)
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 100.)
        s.bait()
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 0.)
        self.advance(2.)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertAlmostEqual(self.a.known[SLOTS][50]["curEnergy"], 2. * 300. / 42.)
        self.assertAlmostEqual(self.a.known[SLOTS][51]["curEnergy"], 2. * 100. / 18.)
        self.advance(12.1)
        hp = s.monsters[b"m"]
        s.orb()
        self.assertLess(s.monsters[b"m"], hp)
        s.bait()
        self.assertFalse(self.c.traps)
        self.advance(4.)
        s.bait()
        self.assertTrue(self.c.traps)

    def test_bait_preview_and_position_event_do_not_place_before_release(self):
        s = self.s
        root = s.start(BAIT)
        s.hit(root + 2, b"m")
        s.prepare(root, BAIT, .23)
        self.advance(1.)
        self.assertFalse(self.c.traps)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 100.)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        self.assertFalse(self.c.traps)
        s.bait()
        self.assertEqual(len(self.c.traps), 3)

    def test_fallback_bait_follows_player_and_expires_when_empty(self):
        s = self.s
        s.position = (22., 0., 30.)
        s.bait()
        self.assertEqual(len(self.c.traps), 3)
        self.assertEqual(len(s.in_space), 2)
        self.assertFalse(s.people)
        self.assertTrue(all(b"SceneModelEffect" in packet for packet in s.in_space.values()))
        self.assertTrue(s.people.isdisjoint(s.monsters))
        self.advance(9.8)
        self.assertEqual(len(self.c.traps), 3)
        self.advance(.4)
        self.assertFalse(self.c.traps)
        self.assertFalse(s.in_space)
        self.assertFalse(s.people)
        self.assertEqual(set(s.guids), {b"p", b"m", b"n"})
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_bait_arms_before_freezing_and_deduplicates_overlapping_traps(self):
        s = self.s
        s.places[b"m"][:] = [2., 0., 6.]
        s.places[b"n"][:] = [35., 0., 36.]
        s.bait([[1.4, 0., 6.], [2., 0., 6.], [2.6, 0., 6.]])
        self.advance(.5)
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertIsNone(s.buff(b"m", 669))
        self.advance(.3)
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.hints, {b"m": 1})
        self.assertEqual(s.buff(b"m", 669)["duration"], 3.)
        self.advance(3.1)
        self.assertIsNone(s.buff(b"m", 669))
        self.assertEqual(s.hints, {b"m": 1})

    def test_bait_can_trigger_on_late_entry(self):
        s = self.s
        s.places[b"m"][:] = [0., 0., 40.]
        s.places[b"n"][:] = [36., 0., 36.]
        s.bait([[0., 0., 6.], [4., 0., 6.], [8., 0., 6.]])
        self.advance(2.)
        self.assertEqual(s.monsters[b"m"], HP)
        s.places[b"m"][:] = [0., 0., 6.]
        self.advance(.2)
        self.assertIsNotNone(s.buff(b"m", 669))
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.monsters[b"n"], HP)

    def test_bait_does_not_freeze_immune_targets(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.bait([[0., 0., 2.], [1., 0., 3.], [2., 0., 4.]])
        self.advance(1.)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 669))
        self.assertLess(s.monsters[b"n"], HP)

    def test_marked_bow_and_sniper_add_energy_and_share_stacks(self):
        s = self.s
        s.orb()
        cid = s.fire()
        self.assertEqual(self.c.stacks, 1)
        self.assertAlmostEqual(self.energy(), 225.)
        before = s.monsters.copy()
        s.hit(cid, b"m", bullet=True)
        self.assertEqual(s.monsters, before)
        self.assertEqual(self.c.stacks, 1)
        self.assertAlmostEqual(self.energy(), 225.)
        self.advance(.7)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertEqual(self.c.stacks, 1)
        before = self.energy()
        s.fire()
        self.assertEqual(self.c.stacks, 2)
        self.assertAlmostEqual(self.energy(), before + 25.)

    def test_unmarked_or_expired_target_does_not_gain_mastery(self):
        s = self.s
        s.orb()
        s.fire(b"n")
        self.assertEqual(self.c.stacks, 0)
        self.assertAlmostEqual(self.energy(), 200.)
        self.advance(10.2)
        before = self.energy()
        s.fire()
        self.assertEqual(self.c.stacks, 0)
        self.assertAlmostEqual(self.energy(), before)

    def test_full_mastery_is_spent_on_following_weapon_hit_once(self):
        s = self.s
        s.orb()
        for n in range(1, 5):
            self.advance(.7)
            s.fire()
            self.assertEqual(self.c.stacks, n)
        self.assertEqual(self.energy(), 300.)
        self.advance(.7)
        hp = s.monsters[b"m"]
        cid = s.fire()
        self.assertGreater(hp - s.monsters[b"m"], s.base)
        self.assertEqual(self.c.stacks, 0)
        after = s.monsters.copy()
        s.hit(cid, b"m", bullet=True)
        self.assertEqual(s.monsters, after)
        self.assertEqual(self.c.stacks, 0)

    def test_immune_weapon_hit_does_not_charge_active_mark(self):
        s = self.s
        s.orb()
        s.npcs[b"m"].immune = True
        hp = s.monsters[b"m"]
        s.fire()
        self.assertEqual(hp, s.monsters[b"m"])
        self.assertEqual(self.c.stacks, 0)
        self.assertEqual(self.energy(), 200.)

    def test_super_uses_native_replacement_and_restores_after_manual_exit(self):
        s = self.s
        s.cast(SUPER)
        self.assertTrue(self.c.in_super)
        self.assertEqual(self.a.form["TransformID"], 14)
        self.assertEqual(self.a.form["keepEnergy"], 30)
        self.assertEqual(s.player["SuperAbility_transformID"], 14)
        self.assertEqual(s.player[SLOTS][60]["skillID"], BEAM)
        self.assertEqual(s.player[SLOTS][3]["curEnergy"], 0.)
        self.advance(1.3)
        s.beam(b"m")
        self.assertLess(s.monsters[b"m"], HP)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 14)
        self.assertIsNone(self.a.form)
        self.assertFalse(self.c.in_super)
        self.assertEqual(s.player["SuperAbility_transformID"], 0)
        self.assertNotIn(BEAM, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        self.assertEqual(s.player[SLOTS][50]["skillID"], ORB)
        self.assertEqual(s.player[SLOTS][51]["skillID"], BAIT)
        hp = s.monsters.copy()
        s.beam(b"m")
        self.assertEqual(s.monsters, hp)
        s.cast(SUPER)
        self.assertIsNone(self.a.form)

    def test_beam_requires_transformation_and_actual_hit(self):
        s = self.s
        s.beam(b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        s.cast(SUPER)
        self.advance(1.5)
        s.beam()
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_one_beam_counts_each_target_once(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.2)
        cid = s.beam(b"m", b"n")
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        hp = s.monsters.copy()
        s.hit(cid, b"m", b"n")
        self.assertEqual(s.monsters, hp)

    def test_beam_charge_improves_damage(self):
        def damage(seconds):
            arena = Arena()
            arena.cast(SUPER)
            arena.beam(b"m", seconds=seconds)
            return HP - arena.monsters[b"m"]
        short = damage(.45)
        self.assertGreater(short, 0.)
        self.assertGreater(damage(2.5), short)

    def test_cancelled_beam_has_no_damage(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.2)
        root = s.start(BEAM)
        s.prepare(root, BEAM, 2.)
        s.rpc((5, {1: root, 57: 5}))
        s.release(root)
        s.hit(s.effect(root, 314, root + 2), b"m")
        self.assertEqual(s.monsters[b"m"], HP)

    def test_super_timeout_and_full_cooldown(self):
        s = self.s
        s.cast(SUPER)
        self.advance(30. + abilities.EXIT_AFTER + .2)
        self.assertIsNone(self.a.form)
        self.assertNotIn(BEAM, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        s.cast(SUPER)
        self.assertIsNone(self.a.form)
        self.advance(96.9)
        s.cast(SUPER)
        self.assertIsNotNone(self.a.form)

    def test_switching_role_clears_active_effects(self):
        s = self.s
        s.orb()
        s.fire()
        s.bait()
        self.assertTrue(self.c.traps)
        self.assertEqual(self.c.stacks, 1)
        s.characters.role = "h308"
        self.a.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.assertFalse(self.c.traps)
        self.assertFalse(s.in_space)
        self.assertFalse(s.people)
        self.assertEqual(set(s.guids), {b"p", b"m", b"n"})
        self.assertEqual(self.c.stacks, 0)
        self.assertIsNone(s.buff(b"m", 671))
        self.assertTrue({ORB, BAIT, SUPER, BEAM, PASSIVE, MASTERY}.isdisjoint(s.player[SKILLS]))
        before = s.monsters.copy()
        s.orb()
        self.advance(12.)
        self.assertEqual(s.monsters, before)

    def test_death_ends_traps_and_resets_slots(self):
        s = self.s
        s.orb()
        s.fire()
        s.bait()
        self.assertTrue(self.c.traps)
        s.combat.dead = True
        self.advance(.3)
        self.assertFalse(self.c.traps)
        self.assertFalse(s.in_space)
        self.assertFalse(s.people)
        self.assertEqual(set(s.guids), {b"p", b"m", b"n"})
        self.assertIsNone(s.buff(b"m", 671))
        self.assertEqual(self.c.stacks, 0)
        self.assertFalse(self.c.cds)
        self.assertEqual(self.energy(), 300.)
        before = s.monsters.copy()
        self.advance(2.)
        self.assertEqual(s.monsters, before)
        s.combat.dead = False
        self.advance(1.6)
        for state in (self.a.known, s.player):
            self.assertEqual(state[SLOTS][50]["curEnergy"], 300.)
            self.assertEqual(state[SLOTS][51]["curEnergy"], 100.)
            self.assertEqual(state[SLOTS][3]["curEnergy"], 130.)
        s.bait()
        self.assertTrue(self.c.traps)

    def test_native_abilities_can_still_release_in_super(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.2)
        s.orb()
        self.assertAlmostEqual(self.energy(), 200.)
        self.assertIsNotNone(s.buff(b"m", 671))
        s.bait()
        self.assertEqual(len(self.c.traps), 3)
        self.assertTrue(self.c.in_super)
        self.assertEqual(s.player[SLOTS][60]["skillID"], BEAM)
        before = s.monsters[b"n"]
        s.beam(b"n")
        self.assertLess(s.monsters[b"n"], before)

    def test_placeholder_bait_uses_forward_vector_and_independent_trigger_points(self):
        s = self.s
        s.position = (22., 0., 30.)
        s.places[b"m"][:] = [22., 0., 34.3]
        s.places[b"n"][:] = [40., 0., 40.]
        s.bait()
        self.advance(.8)
        self.assertIsNotNone(s.buff(b"m", 669))
        self.assertEqual(len(self.c.traps), 2)
        first = s.monsters[b"m"]
        s.places[b"m"][:] = [24.8, 0., 34.3]
        s.places[b"n"][:] = [19.2, 0., 34.3]
        self.advance(.3)
        self.assertEqual(s.monsters[b"m"], first)
        self.assertLess(s.monsters[b"n"], HP)
        self.assertIsNotNone(s.buff(b"n", 669))

    def test_transition_during_bait_preview_discards_late_release(self):
        s = self.s
        root = s.start(BAIT)
        s.prepare(root, BAIT, .23)
        s.arrived = False
        self.advance(.2)
        s.arrived = True
        self.advance(.3)
        s.rpc((5, {1: root, 57: 3}))
        self.assertFalse(self.c.traps)
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 100.)
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_mastery_display_syncs_and_fades_with_670(self):
        s = self.s
        self.assertEqual(s.player[SLOTS][95]["curEnergy"], 0.)
        s.orb()
        s.fire()
        self.assertEqual(s.player[SLOTS][95]["curEnergy"], 25.)
        self.assertIsNotNone(s.buff(b"p", 670))
        self.advance(1.)
        s.fire()
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertEqual(self.a.known[SLOTS][95]["curEnergy"], 50.)
        self.advance(11.5)
        self.assertEqual(self.c.stacks, 2)
        self.advance(.7)
        self.assertIsNone(s.buff(b"p", 670))
        self.assertEqual(self.c.stacks, 0)
        self.assertEqual(s.player[SLOTS][95]["curEnergy"], 0.)

    def test_hold_time_caps_and_does_not_bank_across_beams(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.4)
        s.beam(b"m", seconds=2.)
        normal = HP - s.monsters[b"m"]
        self.advance(1.8)
        s.beam(b"n", seconds=6.)
        self.assertAlmostEqual(HP - s.monsters[b"n"], normal)
        self.advance(1.8)
        before = s.monsters[b"n"]
        s.beam(b"n", seconds=.4)
        self.assertLess(before - s.monsters[b"n"], normal)

    def test_super_does_not_allow_late_beam_damage_after_exit(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.2)
        root = s.start(BEAM)
        s.prepare(root, BEAM, 1.4)
        s.rpc((5, {1: root, 57: 3}))
        cid = s.effect(root, 314, root + 2)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 14)
        s.hit(cid, b"m")
        self.assertEqual(s.monsters[b"m"], HP)

    def test_full_orb_meter_does_not_grow_above_banked_limit(self):
        s = self.s
        s.orb()
        self.advance(9.)
        s.fire()
        self.advance(.7)
        s.fire()
        self.assertEqual(self.energy(), 300.)
        self.assertEqual(s.player[SLOTS][50]["curEnergy"], 300.)
        self.advance(7.)
        s.orb()
        self.assertEqual(self.energy(), 200.)

    def test_impact_and_expansion_can_hit_different_targets_once(self):
        s = self.s
        root = s.cast(ORB)
        parent = s.effect(root, 310, root + 2)
        s.hit(parent, b"m")
        sub = s.effect(parent, 309, root + 4)
        s.hit(sub, b"m", b"n")
        self.assertEqual(s.hints, {b"m": 1, b"n": 1})
        self.assertIsNotNone(s.buff(b"m", 671))
        self.assertIsNotNone(s.buff(b"n", 671))

    def test_passive_meter_refreshes_on_second_hit_and_expires(self):
        s = self.s
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 0.)
        s.orb()
        self.assertIsNotNone(s.buff(b"p", 617))
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 100.)
        self.advance(6.)
        s.orb(b"n")
        self.advance(5.)
        self.assertIsNone(s.buff(b"m", 671))
        self.assertIsNotNone(s.buff(b"n", 671))
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertEqual(self.a.known[SLOTS][90]["curEnergy"], 100.)
        self.advance(5.2)
        self.assertIsNone(s.buff(b"p", 617))
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 0.)

    def test_beam_reacts_to_marked_target_only(self):
        s = self.s
        s.orb(b"m")
        s.cast(SUPER)
        self.advance(1.3)
        before = s.monsters.copy()
        s.beam(b"m", b"n")
        by_target = {k: before[k] - s.monsters[k] for k in before}
        self.assertAlmostEqual(by_target[b"m"], 1.25 * by_target[b"n"])

    def test_beam_freeze_bonus_does_not_multiply_again_with_mark(self):
        s = self.s
        s.places[b"n"][:] = [35., 0., 36.]
        s.orb(b"m")
        s.bait([[0., 0., 2.], [1., 0., 3.], [2., 0., 4.]])
        self.advance(.8)
        self.assertTrue(self.c.stunned(b"m", self.now))
        self.assertTrue(self.c.has(b"m", 671, self.now))
        s.cast(SUPER)
        self.advance(1.2)
        before = s.monsters.copy()
        s.beam(b"m", b"n")
        by_target = {k: before[k] - s.monsters[k] for k in before}
        self.assertAlmostEqual(by_target[b"m"], 1.25 * by_target[b"n"])

    def test_orphaned_and_late_impacts_do_not_count_as_weapon_fire(self):
        s = self.s
        orphan = s.effect(777, 309, 779)
        s.hit(orphan, b"m")
        root = s.cast(ORB)
        cid = s.effect(root, 310, root + 2)
        self.advance(3.2)
        s.hit(cid, b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertIsNone(s.buff(b"m", 671))


if __name__ == "__main__":
    unittest.main()
