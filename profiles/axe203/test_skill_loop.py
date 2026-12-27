"""Exercise the isolated 203 SkillLite adapter with synthetic battle events.

No sockets, game, or user data. Only the copied practice tables are loaded.
Use the same event ordering as a player command, including repeated contacts
from the borrowed skill, then inspect HP and the outgoing property updates.
"""
from copy import deepcopy
from itertools import count
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve()
PROFILE = HERE.parent
sys.path.insert(0, str(PROFILE / "server"))
sys.dont_write_bytecode = True
# A file cannot also be a directory. No real profile is read by GateDb.
with patch.dict(os.environ, DRGATE_DB=str(HERE / "unused.json")):
    import gate
    import prologue
    import combat
    import abilities
    import characters
    import axe
from axe_rules import Tuning


ROLE = 'h212'
Q, V, F, SPIN = 1792, 1309, 1310, 1312
GUN = 'aw06c01'
SKILLS, SLOTS = 'SkillLite_skillData', 'Slot_slotData'
T = Tuning()


class Arena(prologue.Prologue):
    """Minimal in-memory environment using real combat and skill handlers."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar = b'p', {}
        self.space_id, self.spaceno = 'practice', 100201
        self.arrived = self.landed = True
        self.position = (0., 0., 0.)
        self.characters = NS(role=ROLE)
        self.sparrow = NS(eid=b'sparrow')
        self.guids = {b'p': 1, b'm': 2, b'n': 3}
        self.in_space, self.people = {}, set()
        self.places = {b'm': [0., 0., 3.], b'n': [1., 0., 4.]}
        self.full = {mob: 50_000. for mob in self.places}
        self.monsters = self.full.copy()
        self.npcs = {mob: NS(eid=mob, prefab_id='Common_Fallen_Dreg_Pistol_Normal',
                             pos=xyz, immune=False, bursts=False, elite=False, boss=False)
                     for mob, xyz in self.places.items()}
        self.enemies = NS(find=self.npcs.get)
        self.bounties, self.strikes = Mock(), Mock(kills=0)
        self.race, self.rewards, self.more_ammo = Mock(), Mock(), Mock()
        self.relics = NS(level=lambda skill: 1)
        self.slot = 'kinetic'
        self.ammo[self.slot] = ['weapon1', GUN, 40, 240]
        self.equipped = {self.slot: tuple(self.ammo[self.slot][:2])}
        self.props = {k: {} for k in self.guids}
        self.hero = self.props[self.avatar_id]
        self.sent, self.messages, self.hit_log = [], [], []
        self.log = self.messages.append
        self.serial = count(100, 50)
        self.combat = combat.Combat(self)
        self.combat.full = dict(hp=500., shield=200.)
        self.combat.life = self.combat.full.copy()
        self.combat.strength = lambda *args, **kwargs: (10., False)
        self.combat.skilled = lambda kind: 1.
        self.abilities = abilities.Abilities(self)
        self.set_props(self.avatar_id, self.abilities.first(ROLE, GUN))

    def set_attr(self, eid, path, value):
        row = self.props.setdefault(eid, {})
        for key in path[:-1]:
            row = row.setdefault(key, {})
        if value is None:
            row.pop(path[-1], None)
        else:
            row[path[-1]] = deepcopy(value)

    def set_props(self, eid, updates):
        self.props.setdefault(eid, {}).update(deepcopy(updates))

    def entity_call(self, name, *args, **kwargs):
        self.sent.append((name, args))

    call = entity_call

    def damage(self, target, hit, amount, weak=False, how=None):
        before = self.monsters[target]
        super().damage(target, hit, amount, weak, how)
        if self.monsters[target] < before:
            self.hit_log.append((target, how, before - self.monsters[target]))

    def rpc(self, *commands, owner='p'):
        batch = [[owner, *commands[0]], *commands[1:]]
        self.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.avatar_id, batch)

    def cast(self, skill, owner='p', root=None):
        cid = next(self.serial) if root is None else root
        self.rpc((1, {1: cid, 10: skill, 202: True}), (5, {1: cid, 57: 1}),
                 (5, {1: cid, 57: 2}), (5, {1: cid, 57: 3}), owner=owner)
        return cid

    def contact(self, source, spell, targets=(b'm', b'n')):
        hits = [{21: k.decode(), 26: 'b21', 27: self.places[k][:]} for k in targets]
        self.rpc((2, {1: source+2, 3: source, 11: spell,
                      106: [0., 1., 0.], 107: [0., 0., 1.]}),
                 (3, {1: source+2, 16: hits}), (3, {1: source+2, 16: hits}))

    def fire(self):
        cid = next(self.serial)
        self.rpc((1, {1: cid, 10: 100001}), (5, {1: cid, 57: 3, 210: cid}),
                 (2, {1: cid+2, 3: cid, 14: 1602}),
                 (3, {1: cid+2, 71: 1, 16: [{21: 'm', 26: 'b21', 27: self.places[b'm'][:]}]}))


class TestSession(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        for key in ('time.monotonic', 'time.time'):
            timer = patch(key, side_effect=lambda: self.now)
            timer.start()
            self.addCleanup(timer.stop)
        loop = patch('asyncio.get_running_loop', return_value=Mock())
        loop.start()
        self.addCleanup(loop.stop)
        self.s = Arena()
        self.a = self.s.abilities
        self.k = self.a.practice_kit
        self.assertIsInstance(self.k, axe.AxeKit)
        self.a.tick(self.now)

    def advance(self, seconds):
        end = round(self.now + seconds, 5)
        while self.now < end:
            self.now = min(end, round(self.now+.1, 5))
            self.a.tick(self.now)

    def amounts(self, target=b'm'):
        return [round(amount, 5) for mob, skill, amount in self.s.hit_log if mob == target]

    def test_slots(self):
        self.assertEqual([self.a.own[k] for k in (Q, V, F)], [10, 9, 12])
        for slot, k in ((51, Q), (50, V), (3, F)):
            self.assertEqual(self.s.hero[SLOTS][slot]['skillID'], k)
        self.assertNotIn(1308, self.s.hero[SKILLS])
        self.assertNotIn(1291, self.s.hero[SKILLS])
        for slot, cooldown in ((51, T.q_cd), (50, T.v_cd), (3, T.f_cd)):
            data = self.s.hero[SLOTS][slot]
            self.assertAlmostEqual(data['rateData']['base']['rate'], data['maxEnergy']/cooldown)

    def test_foreign_commands_dont_cast(self):
        for k in (Q, V, F):
            self.s.cast(k, owner="other")
        self.advance(2.)
        self.assertFalse(self.s.hit_log)
        self.assertIsNone(self.a.form)

    def test_q_consumes_donor_contacts_once(self):
        root = self.s.cast(Q)
        self.s.contact(root, 1143)
        self.s.cast(Q, root=root)
        self.advance(.7)
        self.assertFalse(self.s.hit_log)
        self.s.cast(Q)
        self.advance(4.+axe.WINDUP)
        for mob in self.s.places:
            mult = 1. + T.trail_damage  # standing on the strip grants the ally bonus in solo play
            self.assertEqual(self.amounts(mob), [round(T.q_damage*mult, 5)] +
                             [round(T.burn_damage*mult, 5)]*4)
        self.assertFalse(self.a.fires)

    def test_v_repeated_contact_is_one_slash_and_one_blast(self):
        root = self.s.cast(V)
        self.s.contact(root, 779)
        self.s.contact(root, 779)
        self.s.cast(V)
        self.advance(1.5)
        self.assertEqual(self.amounts(), [T.v_damage, T.v_damage])
        self.assertEqual(self.amounts(b'n'), [T.v_damage])

    def test_immunity(self):
        self.s.npcs[b'm'].immune = True
        self.s.cast(Q)
        self.advance(2.)
        self.assertFalse(self.amounts())
        self.assertTrue(self.amounts(b'n'))

    def test_v_immune_contact_cannot_splash_a_neighbor(self):
        self.s.npcs[b'm'].immune = True
        root = self.s.cast(V)
        self.s.contact(root, 779, (b'm',))
        self.advance(1.5)
        self.assertEqual(self.s.hit_log, [])
        self.assertEqual(self.k.shield, 0.)
        self.assertAlmostEqual(self.k.r.remaining('V', self.now), T.v_cd-1.5)

    def test_v_immune_lock_cannot_retarget_a_neighbor(self):
        self.s.cast(V)
        self.s.cs_SkillLite__SetAdsorbTarget(self.s.avatar_id, 'm')
        self.s.npcs[b'm'].immune = True
        self.advance(1.5)
        self.assertEqual(self.s.hit_log, [])
        self.assertIsNone(self.k.locked)
        self.assertEqual(self.k.shield, 0.)

    def test_v_servitor_protected_primary_cannot_explode(self):
        self.s.guarded = lambda target: target == b'm'
        root = self.s.cast(V)
        self.s.contact(root, 779, (b'm',))
        self.advance(1.5)
        self.assertEqual(self.s.hit_log, [])
        self.assertEqual(self.k.shield, 0.)

    def test_v_lock_fallback_prioritizes_selected_target_over_nearest(self):
        self.s.cs_SkillLite__SetAdsorbTarget(self.s.avatar_id, 'n')
        self.assertIsNone(self.k.locked)
        root = self.s.cast(V)
        self.s.cs_SkillLite__SetAdsorbTarget(b'other', 'm')
        self.assertIsNone(self.k.locked)
        self.s.cs_SkillLite__SetAdsorbTarget(self.s.avatar_id, 'n')
        self.assertEqual(self.k.locked, b'n')
        self.advance(1.5)
        self.assertIsNone(self.k.locked)
        self.s.contact(root, 779, (b'm',))
        self.assertEqual(self.amounts(), [T.v_damage])
        self.assertEqual(self.amounts(b'n'), [T.v_damage]*2)

    def test_v_actual_collision_precedes_lock_and_consumes_it(self):
        root = self.s.cast(V)
        self.s.cs_SkillLite__SetAdsorbTarget(self.s.avatar_id, 'm')
        self.s.contact(root, 779, (b'n',))
        self.assertIsNone(self.k.locked)
        self.assertEqual(self.amounts(), [T.v_damage])
        self.assertEqual(self.amounts(b'n'), [T.v_damage]*2)
        self.advance(1.5)
        self.assertEqual(len(self.s.hit_log), 3)

    def test_v_waits_for_slam_then_late_contact_is_ignored(self):
        root = self.s.cast(V)
        self.s.contact(root, 778)
        self.assertFalse(self.s.hit_log)
        self.advance(1.4)
        before = list(self.s.hit_log)
        self.assertEqual(self.amounts(), [T.v_damage]*2)
        self.assertEqual(self.amounts(b'n'), [T.v_damage])
        self.s.contact(root, 779)
        self.assertEqual(self.s.hit_log, before)

    def test_v_execute_refund_and_shield(self):
        self.s.monsters[b'm'] = 4500.
        root = self.s.cast(V)
        self.s.contact(root, 779, (b'm',))
        self.assertEqual(self.s.monsters[b'm'], 0.)
        self.assertEqual(self.s.strikes.kills, 1)
        self.assertEqual(self.amounts(b'n'), [T.v_damage])
        self.assertAlmostEqual(self.k.r.remaining('V', self.now), T.v_cd*(1-T.v_refund))
        self.assertEqual(self.k.shield, 2*T.shield)
        self.assertEqual(self.s.hero["temporaryShield"], self.k.shield)
        incoming = 100.
        expected = max(0., incoming-self.k.shield/combat.SHIELD_RATE)
        self.assertAlmostEqual(self.k.absorb(incoming), expected)
        self.advance(T.shield_time+.2)
        self.assertEqual(self.k.shield, 0.)

    def test_v_does_not_execute_boss(self):
        self.s.monsters[b'm'] = 4500.
        enemy = self.s.npcs[b'm']
        enemy.prefab_id = 'Common_Fallen_Captain_Rifle_Head'
        enemy.boss = True
        root = self.s.cast(V)
        self.s.contact(root, 779, (b'm',))
        self.assertEqual(self.amounts(), [T.v_damage]*2)
        self.assertEqual(self.k.r.remaining('V', self.now), T.v_cd)

    def test_q_double_kill_refunds_only_q_without_phantom_burn(self):
        for who in self.s.monsters:
            self.s.monsters[who] = 5.
        self.s.cast(Q)
        self.advance(.5+axe.WINDUP)
        self.assertEqual(self.s.strikes.kills, 2)
        self.assertAlmostEqual(self.k.r.remaining('Q', self.now), T.q_cd*(1-2*T.q_refund)-.5-axe.WINDUP)
        self.assertEqual(self.k.r.remaining('V', self.now), 0.)
        self.assertEqual(self.k.shield, 2*T.shield)
        self.advance(4.)
        self.assertEqual(len(self.s.hit_log), 2)
        self.assertEqual(self.s.strikes.kills, 2)

    def test_weapon_bonus_while_on_trail(self):
        self.s.cast(Q)
        self.advance(.5+axe.WINDUP)
        self.s.fire()
        self.assertAlmostEqual(self.amounts()[-1], 10.*(1+T.trail_damage))
        self.s.position = (-4., 0., 0.)
        self.s.fire()
        self.assertAlmostEqual(self.amounts()[-1], 10.)

    def test_boost_drain_and_repeated_spin_contacts(self):
        self.s.cast(F)
        root = self.s.cast(SPIN)
        for _ in range(2):
            self.s.contact(root, 740)
        self.assertTrue(self.k.boost)
        self.advance(1.)
        self.assertAlmostEqual(self.k.r.energy, T.f_energy-T.f_boost_drain)
        self.assertEqual(self.amounts(), [T.f_damage]*2)
        self.s.rpc((23, {203: [[root, 3602]]}))
        self.assertFalse(self.k.boost)
        self.advance(1.)
        self.assertAlmostEqual(self.k.r.energy, T.f_energy-T.f_boost_drain-T.f_drain)
        self.assertEqual(self.amounts(), [T.f_damage]*4)

    def test_shots_during_vortex_and_refund(self):
        self.s.monsters[b'm'] = 400.
        self.s.cast(F)
        shooter = NS(pos=(0., 0., 8.), gun=NS(skill=123))
        self.assertAlmostEqual(self.k.absorb(100., shooter, 123), 100.*(1-T.f_reduction))
        self.assertAlmostEqual(self.k.absorb(100., shooter, 999), 100.)
        self.advance(1.)
        self.assertEqual(self.s.strikes.kills, 1)
        self.assertAlmostEqual(self.k.r.energy, T.f_energy-T.f_drain+T.f_refund)
        self.assertGreater(self.k.shield, 0.)
        self.advance(2.)
        self.assertEqual(self.s.strikes.kills, 1)
        self.assertAlmostEqual(self.k.r.energy, T.f_energy-3*T.f_drain+T.f_refund)

    def test_super_and_forced_exit(self):
        self.s.cast(F)
        self.assertEqual(self.a.form['TransformID'], 23)
        self.assertIn(SPIN, self.s.hero[SKILLS])
        loop = self.k.loop
        self.assertTrue(loop)
        self.advance(1.05)
        self.assertEqual(self.amounts(), [T.f_damage]*2)
        gate.GateSession.cs_SuperAbility__OnExitTransform(self.s, self.s.avatar_id, 23)
        self.assertIsNone(self.a.form)
        self.assertNotIn(SPIN, self.s.hero[SKILLS])
        self.assertNotIn(abilities.SUPER_ENERGY, self.s.hero[SLOTS])
        self.assertFalse(self.k.r.active)
        self.assertIsNone(self.k.loop)
        self.assertIn(('SFX.ClearEffectByServer', (loop, True)), self.s.sent)
        self.advance(2.)
        self.assertEqual(len(self.s.hit_log), 4)
        self.s.fire()
        self.assertEqual(self.amounts()[-1], 10.)

    def test_super_timeout(self):
        self.s.cast(F)
        self.advance(14.)
        self.assertIsNone(self.a.form)
        self.assertEqual(self.s.hero['SuperAbility_transformID'], 0)
        self.assertEqual(self.amounts(), [T.f_damage]*20)

    def test_reset_stops_future_hits(self):
        self.s.cast(Q)
        self.advance(1.1)
        self.assertTrue(self.s.hit_log)
        self.a.become('h308', GUN)
        self.s.characters.role = 'h308'
        before = list(self.s.hit_log)
        self.advance(5.)
        self.assertEqual(self.s.hit_log, before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
