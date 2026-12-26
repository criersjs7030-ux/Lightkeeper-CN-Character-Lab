"""Regression tests for the isolated H315 CN profile.

Only synthetic in-memory command sequences and a temporary DB are used.
Numeric expectations reflect this experimental build, not the live service.
"""
from collections import Counter
from copy import deepcopy
from itertools import count
from pathlib import Path
import os
import tempfile
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

PROFILE = Path(__file__).resolve().parent
# Discard ambient launcher settings before gate constructs its module-level DB.
_scratch = tempfile.TemporaryDirectory(prefix="wolf315-test-")
for _key in tuple(os.environ):
    if _key.startswith("DRGATE_"):
        del os.environ[_key]
os.environ["DRGATE_DB"] = str(Path(_scratch.name) / "isolated.json")
sys.path.insert(0, str(PROFILE / "server"))
import gate  # Load the same modules in the same order as the profile server.
import abilities
import characters
import combat
import enemies
import prologue


HP = 100_000.
SIDEARM, CROSSBOW = "aw07c01", "aw20c01"
FIELD, FIELD_PLUS = 1350, 1371
RUSH, RUSH_PLUS, FINISH = 1351, 1397, 1398
SUPER, STRIKE = 1352, 1396
PASSIVE, MASTERY = 1335, 1336
SKILLS, SLOTS = "SkillLite_skillData", "Slot_slotData"
SYNC, DETAIL = "BuffLite_syncBuffData", "BuffLite_detailBuffData"


class Arena(prologue.Prologue):
    """Use the actual handlers and capture property changes in memory."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar, self.space_id = b"p", {}, "arena"
        self.guids, self.in_space, self.people = {b"p": 1, b"m": 2, b"n": 3}, {}, set()
        self.arrived, self.position, self.yaw = True, (0., 0., 0.), 0.
        self.characters, self.sparrow = NS(role="h315"), NS(eid=b"sparrow")
        self.slot = "kinetic"
        self.ammo[self.slot] = ["w", SIDEARM, 200, 200]
        self.ammo["energy"] = ["r", CROSSBOW, 200, 200]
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
        self.hits = []
        self.abilities = abilities.Abilities(self)
        self.set_props(self.avatar_id, self.abilities.first("h315", SIDEARM))
        self.player = self.props[self.avatar_id]

    def damage(self, target, hit, amount, weak=False, how=None):
        before = self.monsters.get(target, 0.)
        super().damage(target, hit, amount, weak, how)
        after = self.monsters.get(target, 0.)
        if before > after:
            self.hits.append((target, how, before - after))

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

    def fire(self, target=b"m"):
        sidearm = self.slot == "kinetic"
        root = self.start(100009 if sidearm else 100001)
        self.rpc((5, {1: root, 57: 3, 210: root, 118: .17}),
                 (2, {1: root + 2, 3: root, 14: 1602 if sidearm else 2703}))
        self.hit(root + 2, target, bullet=True)
        return root + 2

    def wave(self, *targets, skill=FIELD):
        root = self.start(skill)
        if skill == FIELD:
            self.effect(root, 757, root + 2)
        self.release(root)
        # Different projectiles from one release can overlap on a single foe.
        for i, spell in ((4, 755), (6, 760), (8, 762)):
            self.effect(root, spell, root + i)
        if targets:
            self.hit(root + 6, *targets)
        return root

    def volley(self, target=b"m", n=6, skill=RUSH):
        root = self.start(skill)
        self.effect(root, 802, root + 2)
        self.release(root)
        # 777 can carry multiple successive damage reports under one id.
        cid = self.effect(root, 777, root + 4)
        for _ in range(n):
            self.hit(cid, target)
        return root

    def sword(self, *targets):
        root = self.cast(STRIKE)
        # The Super spawns a helper (799), a projectile (798), then a hit
        # region (795). The later fragments (797) open their own region (796).
        helper = self.effect(root, 799, root + 2)
        source = self.effect(helper, 798, root + 4)
        if targets:
            self.hit(source, *targets)
        attack = self.effect(source, 795, root + 6)
        if targets:
            self.hit(attack, *targets)
        return attack

    def stacks(self, target, key):
        for buff in self.props[target].get(SYNC, {}).values():
            if buff["buffID"] == key:
                return buff.get("stackNum", 1)
        return 0

    def choose(self, root, where, skill=RUSH):
        self.rpc((23, {203: [[root, 3811]], 64: [root, "p", skill], 59: 122,
                       205: {17: "centerPosClient_1351_1397", 18: where}}))

    def aimed_rush(self, where=(0., 0., 2.), skill=RUSH, *, release=True, attack=True):
        root = self.start(skill)
        if where is not None:
            self.choose(root, list(where), skill)
        self.effect(root, 802, root + 2)
        if release:
            self.release(root)
        if attack:
            self.effect(root, 777, root + 4)
        self.rpc((5, {1: root, 57: 5}))
        return root + 4


class TestH315(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        for name in ("time.monotonic", "time.time"):
            clock = patch(name, side_effect=lambda: self.now)
            clock.start()
            self.addCleanup(clock.stop)
        self.s = Arena()
        self.a = self.s.abilities
        self.w = self.a.wolf315
        self.a.tick(self.now)
        self.advance(1.6)

    def advance(self, seconds):
        end = round(self.now + seconds, 6)
        while self.now < end:
            self.now = min(end, round(self.now + .1, 6))
            self.a.tick(self.now)

    def test_private_profile_and_db(self):
        self.assertEqual(Path(gate.TABLES).resolve(), PROFILE / "runtime/tables")
        self.assertEqual(Path(gate.DB.path).resolve(), Path(_scratch.name).resolve() / "isolated.json")
        self.assertIn("h315", characters.everybody())
        self.assertEqual(characters.relic("h315"), "relic315")
        self.assertEqual(characters.relic("h308"), "relic308")
        self.assertEqual(combat.table("RoleData")["h315"]["elementType"], 2)

    def test_h315_starts_with_own_weapon_pair(self):
        gear = gate.loadout("test", 315)
        self.assertEqual({k: gear["Backpack_weaponData"][uid]["weaponID"]
                          for k, uid in gear["Equip_weaponUid"].items()},
                         {"kinetic": SIDEARM, "energy": CROSSBOW})
        self.assertEqual(set(gear["Role_roleData"]), {"h315"})

    def test_315_has_own_relic_but_shares_308_awakening_ids(self):
        relics = combat.table("ReliquaryData")
        this, original = relics["315"], relics["308"]
        self.assertEqual(list(map(int, this["activeSkill_1"])), [FIELD, FIELD_PLUS])
        self.assertEqual(list(map(int, this["activeSkill_2"])), [RUSH, RUSH_PLUS, FINISH])
        self.assertEqual(this["activeSkill_2"], original["awokeSkill"])
        self.assertEqual(list(map(int, original["activeSkill_2"])), [1743, 1052])
        self.assertNotIn("awokeItems", this)
        self.assertEqual(int(original["superAbility"]), 1781)
        self.assertEqual(int(this["superAbility"]), SUPER)

    def test_base_buttons_and_slots_do_not_mix_wolf_variants(self):
        s = self.s
        for state in (s.player, self.a.known):
            skills, slots = state[SKILLS], state[SLOTS]
            for slot, skill in ((0, 100009), (51, FIELD), (53, RUSH), (3, SUPER)):
                self.assertIn(skill, skills)
                self.assertEqual(slots[slot]["skillID"], skill)
            self.assertEqual(skills[FIELD]["button"], 10)
            self.assertEqual(skills[SUPER]["button"], 12)
            self.assertGreater(skills[RUSH]["button"], 0)
            self.assertNotEqual(skills[RUSH]["button"], skills[FIELD]["button"])
            self.assertNotIn(STRIKE, skills)
            self.assertTrue({1792, 1053, 1743, 1052, 1781, 1801, 308001, 2983}.isdisjoint(skills))
        self.assertEqual(self.a.place(FIELD), "activeSkill_1")
        self.assertEqual(self.a.place(RUSH), "activeSkill_2")
        self.assertEqual(self.a.place(SUPER), "superAbility")

    def test_weapon_switch_retains_abilities_and_damage(self):
        s = self.s
        for slot, key in (("energy", 100001), ("kinetic", 100009)):
            s.cs_Weapon__OnSetWeapon(b"p", slot)
            for state in (s.player, self.a.known):
                self.assertEqual(state[SLOTS][0]["skillID"], key)
                self.assertTrue({FIELD, RUSH, SUPER} <= state[SKILLS].keys())
            hp = s.monsters[b"m"]
            s.fire()
            self.assertLess(s.monsters[b"m"], hp)
            self.assertEqual(s.monsters[b"n"], HP)

    def test_attacks_do_not_inherit_wolf_super(self):
        self.assertEqual(abilities.form(SUPER)["TransformID"], 21)
        self.assertEqual(abilities.form(SUPER)["ReplaceSkills"], [STRIKE])
        self.assertEqual(abilities.form(1781)["TransformID"], 1)
        self.assertEqual(abilities.form(1781)["ReplaceSkills"], [1801])

    def test_manual_super_exit_returns_original_fire_and_slots(self):
        s = self.s
        s.cast(SUPER)
        self.assertEqual(self.a.form["TransformID"], 21)
        self.assertEqual(s.player["SuperAbility_transformID"], 21)
        self.assertEqual(s.player[SLOTS][60]["skillID"], STRIKE)
        self.assertNotIn(1801, s.player[SKILLS])
        self.assertEqual(self.a.place(STRIKE), "superAbility")
        self.advance(1.4)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 21)
        self.assertIsNone(self.a.form)
        self.assertEqual(s.player["SuperAbility_transformID"], 0)
        self.assertNotIn(STRIKE, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        self.assertNotIn(abilities.SUPER_ENERGY, s.player[SLOTS])
        self.assertEqual(s.player[SLOTS][0]["skillID"], 100009)
        self.assertTrue({FIELD, RUSH} <= s.player[SKILLS].keys())
        s.fire()
        self.assertLess(s.monsters[b"m"], HP)

    def test_super_timeout_releases_fire_button(self):
        s = self.s
        s.cast(SUPER)
        duration = self.a.form["keepEnergy"]
        self.advance(duration - .25)
        self.assertIsNotNone(self.a.form)
        self.advance(.5 + abilities.EXIT_AFTER)
        self.assertIsNone(self.a.form)
        self.assertNotIn(STRIKE, s.player[SKILLS])
        self.assertNotIn(60, s.player[SLOTS])
        s.fire()
        self.assertLess(s.monsters[b"m"], HP)

    def test_foreign_owner_cannot_activate_super_or_cast(self):
        s = self.s
        s.cast(SUPER, owner="other")
        s.cast(FIELD, owner="other")
        s.cast(RUSH, owner="other")
        self.advance(.5)
        self.assertIsNone(self.a.form)
        self.assertFalse(self.a.skills)
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_second_session_is_independent(self):
        other = Arena()
        self.s.cast(SUPER)
        self.assertIsNot(self.w, other.abilities.wolf315)
        self.assertIsNotNone(self.a.form)
        self.assertIsNone(other.abilities.form)
        self.assertNotIn(STRIKE, other.player[SKILLS])
        self.assertEqual(other.player[SLOTS][3]["curEnergy"], other.player[SLOTS][3]["maxEnergy"])

    def test_role_change_restores_h308_without_315_ability_set(self):
        s = self.s
        s.characters.role = "h308"
        self.a.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.advance(.4)
        self.assertTrue({FIELD, FIELD_PLUS, RUSH, RUSH_PLUS, FINISH, SUPER,
                         STRIKE, PASSIVE, MASTERY}.isdisjoint(s.player[SKILLS]))
        self.assertTrue({1792, 1743, 1781} <= s.player[SKILLS].keys())

    def shoot(self, count, target=b"m"):
        for _ in range(count):
            self.s.fire(target)
            self.advance(.18)

    def has(self, target, buff):
        return bool(self.w.has(target, buff, self.now))

    def test_ordinary_hits_build_aggression_and_shadows_independently(self):
        s = self.s
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))
        for i in range(1, 7):
            s.fire()
            self.assertEqual((self.w.stacks, self.w.swords), (min(i, 3), i))
            self.assertEqual(self.has(b"p", 2041), i >= 3)
            self.assertEqual(s.stacks(b"p", 2040), min(i, 3))
            self.assertEqual(s.stacks(b"p", 2100), i)
            self.advance(.2)
        self.assertEqual(HP - s.monsters[b"m"], 6. * s.base)
        self.assertEqual(s.monsters[b"n"], HP)

    def test_sidearm_and_crossbow_can_build_one_chain(self):
        s = self.s
        self.shoot(2)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        s.fire(b"n")
        self.assertEqual((self.w.stacks, self.w.swords), (3, 3))
        self.assertTrue(self.has(b"p", 2041))
        s.cs_Weapon__OnSetWeapon(b"p", "kinetic")
        self.assertEqual(s.stacks(b"p", 2040), 3)
        self.assertEqual(s.stacks(b"p", 2100), 3)
        self.assertTrue(self.has(b"p", 2041))

    def test_seventh_weapon_hit_converts_six_shadows_only_once(self):
        s = self.s
        self.shoot(6)
        before = s.monsters[b"m"]
        s.fire()
        self.assertGreater(before - s.monsters[b"m"], s.base)
        self.assertEqual(self.w.swords, 0)
        self.assertFalse(self.has(b"p", 2100))
        self.assertEqual(self.w.stacks, 3)
        self.advance(.2)
        before = s.monsters[b"m"]
        s.fire()
        self.assertAlmostEqual(before - s.monsters[b"m"], s.base)
        self.assertEqual(self.w.swords, 1)

    def test_eight_and_twelve_second_buffs_expire_separately(self):
        self.shoot(3)
        self.advance(7.6)
        self.assertEqual(self.w.swords, 3)
        self.advance(.4)
        self.assertEqual(self.w.swords, 0)
        self.assertIsNone(self.s.buff(b"p", 2100))
        self.assertTrue(self.has(b"p", 2041))
        self.assertEqual(self.w.stacks, 3)
        self.advance(4.)
        self.assertEqual(self.w.stacks, 0)
        self.assertIsNone(self.s.buff(b"p", 2040))
        self.assertFalse(self.has(b"p", 2041))

    def test_new_hit_extends_existing_stack_expiry(self):
        self.s.fire()
        self.advance(6.)
        self.s.fire()
        self.advance(6.2)
        self.assertEqual((self.w.stacks, self.w.swords), (2, 2))
        self.advance(2.)
        self.assertEqual((self.w.stacks, self.w.swords), (2, 0))
        self.advance(4.)
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))

    def test_immune_target_gives_no_stacks_and_cannot_consume_swords(self):
        s = self.s
        s.npcs[b"n"].immune = True
        s.fire(b"n")
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))
        self.shoot(6)
        s.fire(b"n")
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertEqual(self.w.swords, 6)
        self.assertEqual(self.w.stacks, 3)

    def test_three_stacks_buff_next_wave_and_give_four_second_shield(self):
        s = self.s
        self.shoot(3)
        s.wave(b"m")
        self.assertEqual(self.w.stacks, 0)
        self.assertFalse(self.has(b"p", 2040))
        self.assertFalse(self.has(b"p", 2041))
        self.assertTrue(self.has(b"p", 2070))
        self.assertGreater(self.w.shield, 0.)
        self.advance(3.8)
        self.assertGreater(self.w.shield, 0.)
        self.advance(.4)
        self.assertEqual(self.w.shield, 0.)
        self.assertIsNone(s.buff(b"p", 2070))

    def test_full_passive_applies_to_normal_rush(self):
        self.shoot(3)
        self.s.volley(n=1)
        self.assertTrue(self.has(b"p", 2070))
        self.assertEqual(self.w.stacks, 0)
        self.assertFalse(self.has(b"p", 2041))

    def test_early_cancel_keeps_passive_and_does_not_start_cooldown(self):
        s = self.s
        self.shoot(3)
        before = s.monsters.copy()
        root = s.start(FIELD)
        s.rpc((5, {1: root, 57: 5}))
        s.hit(s.effect(root, 755, root + 4), b"m")
        self.advance(.4)
        self.assertEqual(s.monsters, before)
        self.assertEqual(self.w.stacks, 3)
        self.assertFalse(self.has(b"p", 2070))
        self.assertNotIn(FIELD, self.w.cds)

    def test_wave_first_hit_opens_field_and_ticks_every_second(self):
        s = self.s
        s.wave(b"m")
        initial = s.monsters[b"m"]
        self.assertLess(initial, HP)
        self.advance(.8)
        self.assertAlmostEqual(s.monsters[b"m"], initial)
        self.assertTrue(self.has(b"m", 2063))
        self.assertTrue(self.has(b"m", 2064))
        self.advance(.4)
        tick = initial - s.monsters[b"m"]
        self.assertGreater(tick, 0.)
        self.advance(1.)
        self.assertAlmostEqual(initial - s.monsters[b"m"], 2 * tick)
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))

    def test_wave_without_contact_never_hurts_nearby_targets(self):
        self.s.wave()
        self.advance(3.)
        self.assertEqual(set(self.s.monsters.values()), {HP})
        self.assertFalse(self.has(b"m", 2064))
        self.assertFalse(self.has(b"n", 2063))

    def test_duplicate_wave_collision_is_not_an_additional_hit(self):
        s = self.s
        root = s.wave(b"m")
        hit = s.monsters[b"m"]
        self.assertLess(hit, HP)
        s.hit(root + 6, b"m", b"m")
        self.assertAlmostEqual(s.monsters[b"m"], hit)

    def test_wave_affects_multiple_enemies_without_enabling_immune_target(self):
        s = self.s
        s.npcs[b"n"].immune = True
        s.wave(b"m", b"n")
        self.advance(2.2)
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertFalse(self.has(b"n", 2064))
        self.assertFalse(self.has(b"n", 2063))

    def test_field_does_not_follow_the_enemy_out_of_range(self):
        s = self.s
        s.wave(b"m")
        self.advance(.2)
        s.places[b"m"][:] = [40., 0., -40.]
        before = s.monsters[b"m"]
        self.advance(1.3)
        self.assertEqual(s.monsters[b"m"], before)

    def test_field_expires_and_stops_damage(self):
        self.s.wave(b"m")
        self.advance(13.2)
        before = self.s.monsters.copy()
        self.advance(3.)
        self.assertEqual(before, self.s.monsters)
        self.assertFalse(self.has(b"m", 2063))
        self.assertFalse(self.has(b"m", 2064))

    def test_field_and_rush_are_independent_with_shared_variant_cooldowns(self):
        s = self.s
        start = self.now
        s.wave(b"m")
        self.assertAlmostEqual(self.w.cds[FIELD] - start, 13.)
        self.assertNotIn(RUSH, self.w.cds)
        self.advance(.6)
        s.volley(target=b"n", n=1)
        self.assertAlmostEqual(self.w.cds[RUSH] - self.now, 13.)
        self.assertLess(s.monsters[b"n"], HP)
        before = s.monsters.copy()
        s.wave(b"m", skill=FIELD_PLUS)
        s.volley(skill=RUSH_PLUS)
        self.assertEqual(s.monsters, before)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertAlmostEqual(self.w.cds[FIELD], start + 13.)
        self.assertAlmostEqual(self.w.cds[RUSH], start + 13.6)
        self.advance(13.1)
        before = s.monsters[b"n"]
        s.volley(target=b"n", n=1)
        self.assertLess(s.monsters[b"n"], before)

    def test_rush_reuses_effect_id_and_caps_six_real_slashes(self):
        s = self.s
        self.shoot(3)
        root = s.volley(n=0, skill=RUSH_PLUS)
        before = s.monsters.copy()
        s.hit(root + 2, b"m")
        self.assertEqual(s.monsters, before)
        for i in range(6):
            hp = s.monsters[b"m"]
            s.hit(root + 4, b"m")
            self.assertLess(s.monsters[b"m"], hp)
            self.advance(.1)
        before = s.monsters.copy()
        s.hit(root + 4, b"m")
        s.hit(s.effect(root, 777, root + 14), b"n")
        self.assertEqual(s.monsters, before)

    def test_rush_end_and_preview_cannot_deal_phantom_damage(self):
        s = self.s
        root = s.start(FIELD)
        s.hit(s.effect(root, 757, root + 2), b"m")
        s.cast(FINISH)
        self.advance(.4)
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertNotIn(RUSH, self.w.cds)

    def test_untransformed_sword_chain_causes_no_damage(self):
        self.s.sword(b"m", b"n")
        self.assertEqual(set(self.s.monsters.values()), {HP})

    def test_super_hit_chain_ignores_helpers_and_deduplicates_per_target(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        root = s.cast(STRIKE)
        source = s.effect(root, 799, root + 2)
        projectile = s.effect(source, 798, root + 4)
        s.hit(projectile, b"m")
        self.assertEqual(s.monsters[b"m"], HP)
        region = s.effect(projectile, 795, root + 6)
        s.hit(region, b"m", b"n")
        first = s.monsters.copy()
        self.assertLess(max(first.values()), HP)
        s.hit(region, b"m", b"n")
        self.assertEqual(first, s.monsters)
        sub = s.effect(projectile, 797, root + 8)
        s.hit(sub, b"n")
        self.assertEqual(first, s.monsters)
        s.hit(s.effect(sub, 796, root + 10), b"n")
        self.assertLess(s.monsters[b"n"], first[b"n"])

    def test_delayed_super_hit_ignored_after_exit(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        attack = s.sword()
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 21)
        s.hit(attack, b"m")
        self.assertEqual(s.monsters[b"m"], HP)

    def test_new_sessions_do_not_share_passive_or_ability_state(self):
        self.shoot(3)
        self.s.wave(b"m")
        other = Arena()
        other.abilities.tick(self.now)
        other_w = other.abilities.wolf315
        self.assertEqual((other_w.stacks, other_w.swords, other_w.shield), (0, 0, 0.))
        self.assertFalse(other_w.cds)
        self.assertEqual(set(other.monsters.values()), {HP})
        self.assertIsNone(other.buff(b"m", 2064))

    def test_death_removes_active_chains_and_stops_field_damage(self):
        s = self.s
        self.shoot(3)
        s.wave(b"m")
        before = s.monsters.copy()
        s.combat.dead = True
        self.advance(1.5)
        self.assertEqual((self.w.stacks, self.w.swords, self.w.shield), (0, 0, 0.))
        self.assertFalse(self.w.cds)
        self.assertEqual(s.monsters, before)
        self.assertIsNone(s.buff(b"p", 2070))
        self.assertIsNone(s.buff(b"m", 2064))

    def test_role_change_removes_passives_and_stops_ongoing_hits(self):
        s = self.s
        self.shoot(3)
        s.wave(b"m")
        before = s.monsters.copy()
        s.characters.role = "h308"
        self.a.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.advance(1.2)
        self.assertEqual((self.w.stacks, self.w.swords, self.w.shield), (0, 0, 0.))
        self.assertFalse(self.w.cds)
        self.assertEqual(before, s.monsters)
        for buff in (2040, 2041, 2070, 2100):
            self.assertFalse(self.has(b"p", buff))

    def test_sustained_pistol_fire_uses_each_bullet_not_each_trigger(self):
        s = self.s
        root = s.start(100009)
        for i in range(6):
            cid = root + 2 + 2 * i
            s.rpc((5, {1: root, 57: 3, 210: root, 118: .17}),
                  (2, {1: cid, 3: root, 14: 1602}))
            s.hit(cid, b"m", bullet=True)
            self.advance(.15)
        self.assertEqual(self.w.swords, 6)
        self.assertEqual(self.w.stacks, 3)
        self.assertEqual(HP - s.monsters[b"m"], 6. * s.base)

    def test_orphaned_wave_and_sword_never_count_as_weapon_fire(self):
        s = self.s
        for i, spell in enumerate((755, 760, 762, 777, 795, 796, 797, 798, 799)):
            s.hit(s.effect(717, spell, 901 + i * 2), b"m")
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))

    def test_foreign_owner_contact_cannot_use_player_effect(self):
        s = self.s
        root = s.wave()
        s.hit(root + 4, b"m", owner="other")
        self.advance(.2)
        self.assertEqual(s.monsters[b"m"], HP)
        s.hit(root + 4, b"m")
        self.assertLess(s.monsters[b"m"], HP)

    def test_super_second_hit_scales_but_bonus_expires(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        s.sword(b"m")
        base = HP - s.monsters[b"m"]
        self.assertGreater(base, 0.)
        self.advance(.35)
        hp = s.monsters[b"m"]
        s.sword(b"m")
        self.assertGreater(hp - s.monsters[b"m"], base)
        self.advance(5.3)
        hp = s.monsters[b"m"]
        s.sword(b"m")
        self.assertAlmostEqual(hp - s.monsters[b"m"], base)

    def test_super_stacks_have_a_ceiling(self):
        s = self.s
        s.cast(SUPER)
        self.advance(1.3)
        numbers = []
        for _ in range(14):
            before = s.monsters[b"m"]
            s.sword(b"m")
            numbers.append(before - s.monsters[b"m"])
            self.advance(.35)
        self.assertGreater(min(numbers), 0.)
        self.assertLess(numbers[0], numbers[-1])
        self.assertAlmostEqual(numbers[-1], numbers[-3])
        self.assertEqual((self.w.stacks, self.w.swords), (0, 0))

    def test_super_does_not_damage_through_immunity(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.cast(SUPER)
        self.advance(1.3)
        s.sword(b"m")
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertFalse(self.has(b"p", 2173))
        self.assertFalse(self.has(b"m", 2173))

    def test_immune_target_stays_unharmed_during_rush(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.volley(n=3)
        self.advance(.5)
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertFalse(self.has(b"m", 1002))

    def test_rejected_pre_release_cannot_spawn_field(self):
        s = self.s
        root = s.start(FIELD)
        s.effect(root, 757, root + 2)
        s.arrived = False
        self.advance(.4)
        s.arrived = True
        self.advance(1.7)
        s.release(root)
        s.hit(s.effect(root, 760, root + 4), b"m")
        self.advance(1.1)
        self.assertEqual(set(s.monsters.values()), {HP})
        self.assertFalse(self.has(b"m", 2064))

    def test_rush_no_aim_and_no_native_hit_does_not_damage(self):
        self.s.aimed_rush(where=None)
        self.advance(1.8)
        self.assertEqual(set(self.s.monsters.values()), {HP})

    def test_rush_aim_and_release_only_do_not_damage(self):
        self.s.aimed_rush(attack=False)
        self.advance(1.8)
        self.assertEqual(set(self.s.monsters.values()), {HP})

    def test_rush_aim_and_projectile_before_confirm_cannot_damage(self):
        self.s.aimed_rush(release=False)
        self.advance(1.8)
        self.assertEqual(set(self.s.monsters.values()), {HP})
        self.assertNotIn(RUSH, self.w.cds)

    def test_rush_whiffs_on_an_empty_aim_position(self):
        self.s.aimed_rush(where=(50., 0., 40.))
        self.advance(1.8)
        self.assertEqual(set(self.s.monsters.values()), {HP})

    def test_rush_skips_immune_target_in_aim_area(self):
        s = self.s
        s.npcs[b"m"].immune = True
        s.aimed_rush()
        self.advance(1.8)
        self.assertEqual(s.monsters[b"m"], HP)
        self.assertLess(s.monsters[b"n"], HP)

    def test_rush_uses_latest_aim_position(self):
        s = self.s
        s.places[b"n"][:] = [14., 0., 2.]
        root = s.start(RUSH)
        s.choose(root, list(s.places[b"n"]))
        s.choose(root, list(s.places[b"m"]))
        s.release(root)
        s.effect(root, 777, root + 4)
        self.advance(1.8)
        self.assertLess(s.monsters[b"m"], HP)
        self.assertEqual(s.monsters[b"n"], HP)

    def test_rush_one_native_contact_suppresses_all_estimates(self):
        s = self.s
        cid = s.aimed_rush()
        s.hit(cid, b"m")
        self.assertLess(s.monsters[b"m"], HP)
        self.advance(.9)
        self.assertEqual(s.monsters[b"n"], HP)
        self.assertEqual(len(s.hits), 1)

    def test_rush_sparse_packet_cannot_apply_after_death(self):
        s = self.s
        s.aimed_rush()
        s.combat.dead = True
        self.advance(1.8)
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_rush_field_does_not_cross_role_boundary(self):
        s = self.s
        s.aimed_rush()
        s.characters.role = "h308"
        self.a.become("h308", combat.table("RoleData")["h308"]["Slot1Weapon"])
        self.advance(1.8)
        self.assertEqual(set(s.monsters.values()), {HP})

    def test_normal_rush_estimate_caps_three_hits_total_and_ignores_late_native(self):
        s = self.s
        cid = s.aimed_rush()
        self.advance(.3)
        self.assertFalse(s.hits)
        self.advance(.1)
        self.assertEqual(len(s.hits), 1)
        s.hit(cid, b"n")
        self.assertEqual(len(s.hits), 1)
        self.advance(1.5)
        s.hit(cid, b"m")
        self.assertEqual(len(s.hits), 3)
        self.assertEqual(Counter(e for e, _, _ in s.hits), {b"m": 2, b"n": 1})

    def test_empowered_rush_shares_six_slashes_across_nearest_three(self):
        s = self.s
        self.shoot(3)
        s.hits.clear()
        for i, eid in enumerate((b"x", b"y"), start=1):
            s.monsters[eid] = HP
            s.places[eid] = [0., 0., 4. + i]
            s.guids[eid] = 5 + i
            s.npcs[eid] = NS(eid=eid, prefab_id=1, immune=False, pos=s.places[eid], bursts=False)
        cid = s.aimed_rush(skill=RUSH_PLUS)
        self.advance(1.8)
        self.assertEqual(Counter(e for e, _, _ in s.hits), {b"m": 2, b"n": 2, b"x": 2})
        self.assertEqual(s.monsters[b"y"], HP)
        s.hit(cid, b"m")
        self.assertEqual(len(s.hits), 6)

    def test_repeated_rush_confirm_and_effect_do_not_duplicate_damage(self):
        s = self.s
        cid = s.aimed_rush()
        s.release(cid - 4)
        s.effect(cid - 4, 777, cid + 2)
        self.advance(2.1)
        self.assertEqual(len(s.hits), 3)

    def test_cancelled_rush_ignores_late_confirmation(self):
        s = self.s
        cid = s.aimed_rush(release=False)
        s.release(cid - 4)
        s.hit(cid, b"m")
        self.advance(1.9)
        self.assertFalse(s.hits)
        self.assertNotIn(RUSH, self.w.cds)

    def test_normal_native_rush_accepts_only_three_contacts_even_if_split(self):
        s = self.s
        root = s.volley(n=0)
        for i in range(6):
            s.hit(root + 4, (b"m", b"n")[i % 2])
            self.advance(.1)
        self.assertEqual(Counter(e for e, _, _ in s.hits), {b"m": 2, b"n": 1})

    def test_late_aim_cannot_arm_fallback(self):
        s = self.s
        cid = s.aimed_rush(where=None)
        s.choose(cid - 4, [0., 0., 2.])
        self.advance(1.8)
        self.assertFalse(s.hits)

    def test_aim_checks_distance_to_player_as_well_as_radius(self):
        s = self.s
        s.places[b"m"][:] = [0., 0., 42.]
        s.aimed_rush(where=(0., 0., 42.))
        self.advance(1.8)
        self.assertFalse(s.hits)

    def test_repeated_weapon_report_does_not_award_extra_stacks(self):
        s = self.s
        cid = s.fire()
        s.hit(cid, b"m", bullet=True)
        self.assertEqual((self.w.stacks, self.w.swords), (1, 1))
        self.assertEqual(len(s.hits), 1)
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 40.)
        self.assertEqual(s.player[SLOTS][95]["curEnergy"], 1.)

    def test_super_manual_exit_does_not_refresh_cooldown(self):
        s = self.s
        start = self.now
        s.cast(SUPER)
        self.assertAlmostEqual(self.w.cds[SUPER], start + 12.)
        self.advance(2.)
        gate.GateSession.cs_SuperAbility__OnExitTransform(s, b"p", 21)
        s.cs_Weapon__OnSetWeapon(b"p", "energy")
        self.assertAlmostEqual(self.a.known[SLOTS][3]["curEnergy"], 50.)
        s.cast(SUPER)
        self.assertIsNone(self.a.form)
        self.advance(10.1)
        s.cast(SUPER)
        self.assertEqual(self.a.form["TransformID"], 21)

    def test_wave_has_one_field_and_one_hit_per_target_despite_three_projectiles(self):
        s = self.s
        root = s.wave(b"m")
        s.hit(root + 4, b"m", b"n")
        s.hit(root + 8, b"n", b"m")
        self.assertEqual(len(self.w.fields), 1)
        self.assertEqual(len(s.hits), 2)
        for e in (b"m", b"n"):
            self.assertTrue(self.has(e, 2152))
            self.assertEqual(self.w.slow(e, self.now), .5)
        self.advance(4.3)
        self.assertEqual(len(s.hits), 10)
        self.assertFalse(self.w.fields)
        for e in (b"m", b"n"):
            self.assertEqual(self.w.slow(e, self.now), 1.)
            self.assertTrue(self.has(e, 2152))
        self.advance(4.)
        self.assertFalse(self.has(b"m", 2152))

    def test_temporary_guard_absorbs_damage_before_regular_shield(self):
        s = self.s
        self.shoot(3)
        s.wave(b"m")
        baseline = s.combat.life.copy()
        guard = self.w.shield
        self.assertGreater(guard, 0.)
        s.combat.wound(None, (guard - 1.) / combat.SHIELD_RATE, None)
        self.assertEqual(s.combat.life, baseline)
        self.assertAlmostEqual(self.w.shield, 1.)
        self.assertAlmostEqual(s.player["temporaryShield"], 1.)
        self.advance(.1)
        s.combat.wound(None, 6. / combat.SHIELD_RATE, None)
        self.assertAlmostEqual(s.combat.life["shield"], baseline["shield"] - 5.)
        self.assertAlmostEqual(s.combat.life["hp"], baseline["hp"])
        self.assertFalse(self.has(b"p", 2070))
        self.assertEqual(self.w.shield, 0.)

    def test_precharged_abilities_do_not_fire_without_three_stacks(self):
        s = self.s
        self.shoot(2)
        before = s.monsters.copy()
        s.wave(b"m", skill=FIELD_PLUS)
        s.aimed_rush(skill=RUSH_PLUS)
        self.advance(1.6)
        self.assertEqual(s.monsters, before)
        self.assertFalse(self.w.cds)
        self.assertEqual(self.w.stacks, 2)

    def test_mismatched_attack_effect_is_ignored_during_transformation(self):
        s = self.s
        root = s.cast(SUPER)
        s.hit(s.effect(root, 795, root + 2), b"m")
        self.assertFalse(s.hits)
        self.assertEqual(self.w.chain, 0)

    def test_respawn_restores_available_meter_state(self):
        s = self.s
        s.wave(b"m")
        self.assertEqual(s.player[SLOTS][51]["curEnergy"], 0.)
        s.combat.dead = True
        self.advance(.4)
        s.combat.dead = False
        self.advance(1.8)
        for state in (s.player, self.a.known):
            for idx in (51, 56, 53, 54, 3):
                slot = state[SLOTS][idx]
                self.assertEqual(slot["curEnergy"], slot["maxEnergy"])
        self.assertFalse(self.w.cds)

    def test_field_slows_server_path_then_restores_speed(self):
        s = self.s
        sim = enemies.Enemies(s)
        npc = s.npcs[b"m"]
        npc.speed = 4.
        npc.way = [[0., 0., 35.]]
        before = npc.pos[2]
        s.wave(b"m")
        sim.advance(npc, False)
        self.assertAlmostEqual(npc.pos[2] - before, .5 * npc.speed * enemies.STEP)
        self.advance(4.5)
        before = npc.pos[2]
        sim.advance(npc, False)
        self.assertAlmostEqual(npc.pos[2] - before, npc.speed * enemies.STEP)

    def test_practice_spawn_requires_role_map_and_flag(self):
        s = self.s
        with patch.object(enemies, "level_groups", return_value=[]):
            for role, space, flag, expected in (
                ("h315", 100201, "1", True),
                ("h315", 100201, "0", False),
                ("h308", 100201, "1", False),
                ("h315", 100101, "1", False),
            ):
                with self.subTest(role=role, space=space, flag=flag), patch.dict(
                        os.environ, DRGATE_WOLF315_RANGE=flag):
                    s.characters.role, s.spaceno = role, space
                    sim = enemies.Enemies(s)
                    sim.arrive()
                    self.assertEqual(sim.practice315, expected)
                    sim.leave()
                    self.assertFalse(sim.practice315)

    def test_three_stacks_have_a_real_damage_effect_on_field_pulses(self):
        s = self.s
        s.wave(b"m")
        normal = HP - s.monsters[b"m"]
        self.advance(1.1)
        ordinary_tick = HP - s.monsters[b"m"] - normal
        self.advance(12.5)
        self.shoot(3)
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 120.)
        start = s.monsters[b"m"]
        s.wave(b"m", skill=FIELD_PLUS)
        empowered = start - s.monsters[b"m"]
        self.assertAlmostEqual(empowered, 1.5 * normal)
        self.advance(1.1)
        self.assertAlmostEqual(start - s.monsters[b"m"] - empowered, 1.5 * ordinary_tick)
        self.assertEqual(s.player[SLOTS][90]["curEnergy"], 0.)
        self.assertEqual(s.player[SLOTS][95]["curEnergy"], 3.)

    def test_early_release_before_passive_setup_preserves_active_cooldown(self):
        s = Arena()
        s.abilities.tick(self.now)
        s.wave(b"m")
        start = self.now
        self.advance(1.6)
        s.abilities.tick(self.now)
        self.assertAlmostEqual(s.abilities.wolf315.cds[FIELD], start + 13.)
        for state in (s.player, s.abilities.known):
            for idx in (51, 56):
                self.assertLess(state[SLOTS][idx]["curEnergy"], 20.)


if __name__ == "__main__":
    unittest.main()
