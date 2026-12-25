"""Isolated tests for the h111 local profile. No launcher, network or live save.

Use the actual RPC decoder, abilities, hp/damage path and table definitions.
Inputs are scripted player reports, a virtual clock, fixed base gun damage and
two NPCs with large health pools. Server output is captured instead of sent.
"""
import collections
import itertools
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import os
import tempfile

PROFILE = Path(__file__).resolve().parent
for key in tuple(os.environ):
    if key.startswith("DRGATE_"):
        del os.environ[key]
_scratch = tempfile.TemporaryDirectory(prefix="character-test-")
os.environ["DRGATE_DB"] = str(Path(_scratch.name) / "test.json")
sys.path.insert(0, str(PROFILE / 'server'))
import gate  # Imports the server modules in their normal initialization order.
import abilities
import combat
import prologue

GUN = 'aw01c01'
HP = 100_000.0


class Arena(prologue.Prologue):
    def __init__(self):
        self.prologue_init()
        self.calls, self.messages = [], []
        self.log = self.messages.append
        self.avatar_id = b'p'
        self.arrived, self.position = True, (0., 0., 0.)
        self.characters = NS(role='h111')
        self.avatar, self.sparrow = {}, NS(eid=b'sparrow')
        self.slot = 'main'
        self.ammo[self.slot] = ['w', GUN, 200, 200]
        self.monsters.update({b'm': HP, b'n': HP})
        self.places.update({b'm': [0., 0., 2.], b'n': [1., 0., 2.]})
        self.npcs = {k: NS(eid=k, prefab_id=1, immune=False, pos=p)
                     for k, p in self.places.items()}
        self.enemies = NS(find=self.npcs.get)
        self.bounties = NS(super=0, hit=lambda *args: None)
        self.strikes = NS(counts=collections.Counter(), dealt=lambda *args: None)
        self.combat = combat.Combat(self)
        self.combat.full = dict(hp=150., shield=200.)
        self.combat.life = dict(hp=100., shield=0.)
        self.combat.strength = lambda *args: (1., False)
        self.abilities = abilities.Abilities(self)
        self.loadout = self.abilities.first('h111', GUN)
        self.ids = itertools.count(101, 10)

    def send(self, *events, owner='p'):
        packet = [[owner, *events[0]], *events[1:]]
        self.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.avatar_id, packet)

    def record(self, *args, **kwargs):
        self.calls.append((args, kwargs))

    set_attr = set_props = entity_call = record

    def activate(self, skill):
        root = next(self.ids)
        self.send((1, {1: root, 10: skill}), (5, {1: root, 57: 3}))
        return root

    def hit(self, cid, target='m', *, owner='p', blast=1):
        self.send((3, {1: cid, 71: blast, 16: [
            {21: target, 27: list(self.places[target.encode()])}]}), owner=owner)

    def fire(self, target='m', *, grenade=False):
        # The captured gun RPC omits key 10. It supplies bullet key 14,
        # with no spell key 11. The synthesized hit below supplies a target.
        root = next(self.ids)
        self.send((1, {1: root}), (5, {1: root, 57: 1}),
                  (5, {1: root, 57: 3, 210: root}),
                  (2, {1: root+2, 3: root, 14: prologue.GRENADE if grenade else 1003}))
        self.hit(root+2, target, blast=2 if grenade else 1)
        return root+2

    def launch(self, target='m'):
        root = self.activate(584)
        self.send((2, {1: root+2, 3: root, 11: 1318}))
        self.hit(root+2, target)
        self.send((2, {1: root+4, 3: root+2, 11: 1317}))
        return root+4


class TestLoop(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        clock = patch('time.monotonic', side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.s = Arena()
        self.a = self.s.abilities.antonio

    def layers(self, target=b'm'):
        return self.a.invasion.get(target, (0, 0))[1]

    def deploy(self):
        root = self.s.activate(2705)
        self.assertIsNotNone(self.a.construct)
        return root

    def test_loadout_and_no_automatic_attacks(self):
        slots = self.s.loadout['Slot_slotData']
        self.assertEqual([slots[k]['skillID'] for k in (90, 50, 51, 52, 3)],
                         [2565, 2513, 2705, 2708, 520])
        self.assertEqual(slots[90]['curEnergy'], self.a.energy)
        self.assertEqual(self.a.energy, 50)
        root = self.deploy()
        self.s.send((5, {1: root, 57: 3}))  # Repeated release must not recall.
        self.assertIsNotNone(self.a.construct)
        for i in range(12):
            self.now += .1
            self.s.abilities.tick(self.now)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertFalse(self.a.invasion)

    def test_nourish_regen_thresholds_and_slot_updates(self):
        a = self.a
        self.s.abilities.tick(self.now)
        self.assertEqual((a.energy, a.state), (50, 3378))
        for _ in range(11):
            self.now += 1
            self.s.abilities.tick(self.now)
        self.assertEqual((a.energy, a.state), (100, 3379))
        a.change(-51, 'fixture', self.now)
        self.assertEqual((a.energy, a.state), (49, 0))
        updates = [args[2] for args, _ in self.s.calls if len(args) == 3
                   and args[1] == ['Slot_slotData', 90, 'curEnergy']]
        self.assertIn(100, updates)
        self.assertEqual(updates[-1], 49)

    def test_native_passive_once_per_life_and_hold(self):
        s = self.s
        s.guids = {s.avatar_id:1}
        def changed():
            return [args[2] for args,_ in s.calls if len(args)==3 and
                    args[1]==['SkillLite_skillData',2565,'cid']]
        self.s.abilities.tick(self.now)
        self.assertEqual(changed(), [])
        self.s.abilities.tick(self.now+1.5)
        cid = self.a.passive_cid
        self.assertTrue(cid and cid%2==0)
        s.abilities.hold(GUN)
        s.abilities.tick(self.now+4.)
        self.assertEqual(changed(),[cid])
        self.assertEqual(s.abilities.known['SkillLite_skillData'][2565]['cid'],cid)
        s.combat.dead = True
        s.abilities.tick(self.now+5.)
        self.assertEqual(changed(),[cid,0])
        s.combat.dead = False
        s.abilities.tick(self.now+6.)
        s.abilities.tick(self.now+8.)
        self.assertGreater(self.a.passive_cid,cid)
        self.assertEqual(changed(),[cid,0,self.a.passive_cid])

    def test_overload_hysteresis_damage_and_exit(self):
        self.s.combat.life.update(hp=100., shield=20.)
        a = self.a
        a.change(150, 'fixture', self.now)
        self.assertEqual((a.energy, a.state), (150, 3380))
        self.now += 1
        self.s.abilities.tick(self.now)
        self.assertEqual((a.energy, a.state), (140, 3380))
        self.assertEqual(self.s.combat.life, dict(hp=100., shield=9.))
        a.change(20, 'fixture', self.now)
        self.assertEqual(a.energy, 140)
        for _ in range(4):
            self.now += 1
            self.s.abilities.tick(self.now)
        self.assertEqual((a.energy, a.state), (100, 3380))
        self.now += 1
        self.s.abilities.tick(self.now)
        self.assertEqual((a.energy, a.state), (90, 3378))
        self.assertGreaterEqual(self.s.combat.life['hp'], 1)
        hp = self.s.combat.life['hp']
        self.now += 1
        self.s.abilities.tick(self.now)
        self.assertEqual(a.energy, 95)
        self.assertEqual(self.s.combat.life['hp'], hp)

    def test_weapon_mastery_is_per_target_and_every_fifth_hit(self):
        for _ in range(4):
            self.s.fire()
        self.s.fire('n')
        self.assertEqual(self.a.hits.get(b'm'), 4)
        self.assertEqual(self.a.hits.get(b'n'), 1)
        before = self.s.monsters[b'm']
        self.s.fire()
        self.assertEqual(self.a.hits.get(b'm', 0), 0)
        self.assertEqual(self.a.hits.get(b'n'), 1)
        self.assertGreater(before - self.s.monsters[b'm'], 1.)
        self.assertFalse(self.a.invasion)

    def test_assist_threshold_and_half_second_cooldown(self):
        self.deploy()
        self.a.energy = 10
        self.s.fire()
        self.assertEqual(self.layers(), 0)
        self.assertEqual(self.s.monsters[b'm'], HP-1)
        self.a.energy = 10.01
        self.s.fire()
        self.assertEqual(self.layers(), 2)
        self.assertLess(self.a.move_factor(b'm'), 1)
        self.assertAlmostEqual(self.a.energy, 5.01)
        self.a.energy = 60
        self.now = 1000.499
        self.s.fire()
        self.assertEqual(self.layers(), 2)
        self.now = 1000.5
        self.s.fire()
        self.assertEqual(self.layers(), 4)
        self.assertAlmostEqual(self.a.energy, 55.)

    def test_trait_bounce_uses_energy_before_assist_cost(self):
        for e, enabled, expected_bounce in ((99.99, True, False), (100., False, False), (100., True, True)):
            with self.subTest(energy=e, trait=enabled):
                s = Arena()
                a = s.abilities.antonio
                s.activate(2705)
                a.trait508 = enabled
                a.energy = e
                s.fire()
                self.assertLess(s.monsters[b'm'], HP-1)
                self.assertEqual(s.monsters[b'n'] < HP, expected_bounce)
                self.assertAlmostEqual(a.energy, e-5)

    def test_recall_and_expiration(self):
        self.deploy()
        self.s.fire()
        self.assertEqual(self.layers(), 2)
        self.s.activate(2708)
        self.assertIsNone(self.a.construct)
        self.now += .6
        self.s.fire()
        self.assertEqual(self.layers(), 2)
        self.now += 8
        self.s.abilities.tick(self.now)
        self.assertEqual(self.layers(), 0)
        self.assertEqual(self.a.move_factor(b'm'), 1.)

    def test_pc_button_alternates_without_an_extra_slot_charge(self):
        s, a = self.s, self.a
        def buttons():
            return [s.abilities.known['SkillLite_skillData'][i]['button'] for i in (2705, 2708)]
        def charges():
            return [args[2] for args, _ in s.calls if len(args) == 3 and
                    args[1] == ['Slot_slotData', 51, 'curEnergy']]
        self.assertEqual(buttons(), [9, 0])
        root = self.deploy()
        self.assertEqual(buttons(), [0, 9])
        s.abilities.hold(GUN)
        self.assertEqual(buttons(), [0, 9])
        s.send((1, {1:root, 10:2705}), (5, {1:root, 57:3}))
        self.assertIsNotNone(a.construct)
        s.activate(2708)
        self.assertEqual(buttons(), [9, 0])
        self.assertEqual(charges(), [0.])
        self.now += 2.
        self.deploy()
        s.activate(2705)  # older client still sending CREATE instead of RECALL
        self.assertIsNone(a.construct)
        self.assertEqual(buttons(), [9, 0])
        self.assertEqual(charges(), [0., 0.])
        self.assertEqual(a.energy, 50.)

    def test_debit_visible_for_a_second_then_regeneration(self):
        s, a = self.s, self.a
        a.change(50, 'fixture', self.now)
        s.abilities.tick(self.now)
        self.deploy()
        self.now += .98
        s.fire()
        self.assertEqual(a.energy, 95)
        for offset in (.03, .3, .99):
            s.abilities.tick(self.now + offset)
            self.assertEqual(a.energy, 95)
        s.abilities.tick(self.now + 1.)
        self.assertEqual(a.energy, 100)

    def test_summon_proxy_registration_and_cleanup(self):
        # Capture NPC creation and effect requests without launching a client.
        s = self.s
        s.people, s.guids, s.in_space = set(), {s.avatar_id: 1}, {}
        def place(kind, properties, position):
            eid = ('proxy'+str(next(s.ids))).encode()
            s.in_space[eid] = (kind, properties, position)
            s.guids[eid] = len(s.guids) + 1
            return eid
        s.create_in_space = place
        s.call = s.record
        self.deploy()
        base = self.a.visual
        self.now += .5
        s.abilities.tick(self.now)
        self.assertIn(base, s.people)
        self.assertEqual(s.in_space[base][0], 'Npc')
        self.assertNotIn(base, s.monsters)
        s.activate(520)
        self.assertNotIn(base, s.in_space)
        self.assertEqual(s.people, {self.a.visual})
        self.now += .5
        s.abilities.tick(self.now)
        s.abilities.leave()
        self.assertFalse(s.in_space)
        self.assertFalse(s.people)
        attached = [(args[1], args[2], kw['eid']) for args, kw in s.calls
                    if args[0] == 'SFX.PlayEffectCharIDByServer']
        cleared = [(args[1], kw['eid']) for args, kw in s.calls
                   if args[0] == 'SFX.ClearEffectByServer' and args[2] is True]
        self.assertEqual([e[1] for e in attached], ['e111a1_nectarBall', 'e111s1_flowers'])
        self.assertEqual(attached[0][2], base)
        self.assertEqual(cleared, [(key, eid) for key, _, eid in attached])

    def test_marker_attaches_once_and_is_removed_on_recall_and_expiry(self):
        s, a = self.s, self.a
        s.people, s.guids, s.in_space = set(), {s.avatar_id: 1}, {}
        def place(kind, properties, position):
            eid = str(next(s.ids)).encode()
            s.in_space[eid] = (kind, properties, position)
            s.guids[eid] = len(s.guids) + 1
            return eid
        s.create_in_space = place
        s.call = s.record
        def markers():
            return [args for args, _ in s.calls if args[0] == 'SFX.PlayEffectCharIDByServer'
                    and args[2] == 'e111a1_nectarBall']
        self.deploy()
        self.assertFalse(markers())
        self.now += .7
        s.abilities.tick(self.now)
        self.now += 2.
        s.abilities.tick(self.now)
        self.assertEqual(len(markers()), 1)
        first = markers()[0][1]
        s.activate(2708)
        self.now += 2.
        s.abilities.tick(self.now)
        self.assertEqual(len(markers()), 1)
        self.assertFalse(s.people)
        self.deploy()
        self.now += .5
        s.abilities.tick(self.now)
        self.assertNotEqual(first, markers()[-1][1])
        self.now += 24.
        s.abilities.tick(self.now)
        self.assertEqual(len(markers()), 2)
        self.assertEqual([args[1] for args, _ in s.calls if args[0] == 'SFX.ClearEffectByServer'],
                         [m[1] for m in markers()])
        self.assertEqual(s.abilities.known['SkillLite_skillData'][2705]['button'], 9)
        self.assertIsNone(a.construct)
        self.assertFalse(s.in_space)

    def test_marked_kill_spreads_one_layer_to_nearby_enemy(self):
        s = self.s
        self.deploy()
        s.fire()
        self.assertEqual(self.layers(), 2)
        self.assertEqual(self.layers(b'n'), 0)
        s.npcs[b'm'].bursts = False
        s.more_ammo = lambda *args: None
        s.strikes.kills = 0
        s.race = NS(killed=lambda: None)
        s.rewards = NS(leave=lambda *args: None)
        s.monsters[b'm'] = 1.
        # Keep the normal death path, intercept the delayed removal callback.
        with patch('asyncio.get_running_loop') as loop:
            s.fire()
            loop.return_value.call_later.assert_called_once()
        self.assertEqual(s.monsters[b'm'], 0.)
        self.assertEqual(s.strikes.kills, 1)
        self.assertEqual(self.layers(), 0)
        self.assertNotIn(b'm', self.a.hits)
        self.assertLess(s.monsters[b'n'], HP)
        self.assertEqual(self.layers(b'n'), 1)

    def test_duplicate_bullet_cannot_proc_again_after_cooldown(self):
        self.deploy()
        projectile = self.s.fire()
        self.assertEqual(self.layers(), 2)
        self.now += 1.
        self.s.hit(projectile)
        self.assertEqual(self.layers(), 2)
        self.assertEqual(self.a.hits.get(b'm'), 1)

    def test_only_authorized_role_and_transform_create_super_attacks(self):
        # Out-of-form 584 must not be misclassified as an ordinary bullet.
        self.s.hit(self.s.launch())
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.assertFalse(self.a.invasion)
        self.s.activate(520)
        root = self.s.activate(2513)
        self.s.send((2, {1: root+2, 3: root, 11: 1328}))
        self.s.hit(root+2)
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.assertIsNone(self.a.buff)
        self.s.abilities.leave()
        self.s.hit(self.s.launch())
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.assertFalse(self.a.hits)

    def test_full_chain_gun_to_super_flower_and_duplicate(self):
        self.deploy()
        self.a.energy = 70.
        for _ in range(4):
            self.s.fire()
            self.now += .5
        self.assertEqual(self.layers(), 8)
        self.s.activate(520)
        self.assertEqual(self.s.abilities.form['skillID'], 520)
        before = self.s.monsters.copy()
        shot = self.s.launch()
        self.assertEqual(self.s.monsters, before, 'The targeting query must not deal damage')
        self.s.hit(shot)
        self.assertEqual(self.layers(), 0, 'Consume all ten layers under this profile')
        self.assertLess(self.s.monsters[b'm'], before[b'm'])
        self.assertLess(self.s.monsters[b'n'], before[b'n'], 'Flower burst must reach nearby NPC')
        after = self.s.monsters.copy()
        self.s.hit(shot)
        self.assertEqual(self.s.monsters, after)
        self.assertEqual(self.layers(), 0)
        self.assertTrue(any(args[0]=='Behavior.ShowDamageHintList' for args, _ in self.s.calls))

    def test_super_works_without_prior_invasion(self):
        self.s.activate(520)
        shot = self.s.launch()
        self.s.hit(shot)
        self.assertEqual(self.layers(), 2)
        self.assertLess(self.s.monsters[b'm'], HP)
        self.assertEqual(self.s.monsters[b'n'], HP)
        self.s.hit(shot)
        self.assertEqual(self.layers(), 2)
        self.s.abilities.leave()
        self.assertIsNone(self.s.abilities.form)

    def test_invalid_hits_do_not_trigger_weapon_skills(self):
        self.deploy()
        self.s.fire(grenade=True)
        self.s.hit(500, owner='foreign')
        self.s.npcs[b'm'].immune = True
        self.s.fire()
        self.assertFalse(self.a.invasion)
        self.assertFalse(self.a.hits)
        self.s.npcs[b'm'].immune = False
        root = self.s.activate(2513)
        self.s.send((2, {1: 900, 3: root, 11: 1328}))
        self.s.hit(900)
        self.assertFalse(self.a.hits)

    def test_shape_dedup_and_energy_gate(self):
        self.a.energy = 2.99
        blocked = self.s.activate(2513)
        self.s.send((2, {1: blocked+2, 3: blocked, 11: 1328}))
        self.s.hit(blocked+2)
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.a.energy = 3
        root = self.s.activate(2513)
        self.s.send((2, {1: root+2, 3: root, 11: 1328}))
        self.s.hit(root+2)
        after = self.s.monsters[b'm']
        self.assertLess(after, HP)
        self.s.send((2, {1: root+4, 3: root, 11: 1329}))
        self.s.hit(root+4)
        self.assertEqual(self.s.monsters[b'm'], after)
        self.assertFalse(self.a.hits)

    def test_death_scene_or_role_reset_clears_stale_state(self):
        for reason in ('death', 'scene', 'role'):
            with self.subTest(reason=reason):
                s = Arena()
                a = s.abilities.antonio
                s.activate(2705)
                s.fire()
                self.assertTrue(a.invasion)
                if reason=='death':
                    s.combat.dead = True
                elif reason=='role':
                    s.characters.role = 'h114'
                else:
                    s.begin_mission(None)
                s.abilities.tick(self.now)
                self.assertFalse(a.invasion)
                self.assertFalse(a.hits)
                self.assertIsNone(a.construct)

    def test_other_character_still_shoots_without_antonio(self):
        self.s.characters.role = 'h114'
        self.s.fire()
        self.assertEqual(self.s.monsters[b'm'], HP-1)
        self.assertFalse(self.a.invasion)
        self.assertFalse(self.a.hits)


if __name__ == '__main__':
    unittest.main(verbosity=2)
