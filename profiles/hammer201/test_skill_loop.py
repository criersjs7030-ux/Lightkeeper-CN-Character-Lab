"""Exercise the isolated hammer 201 SkillLite adapter with synthetic battle events.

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
    import hammer
from hammer import Q,V,F,SHOT


ROLE = 'h212'

GUN = 'aw06c01'
SKILLS, SLOTS = 'SkillLite_skillData', 'Slot_slotData'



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
        self.bounties, self.strikes = Mock(), Mock(kills=0,counts={combat.HEALED:0.})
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
        self.assertIsInstance(self.k, hammer.HammerKit)
        self.a.tick(self.now)

    def advance(self, seconds):
        end = round(self.now + seconds, 5)
        while self.now < end:
            self.now = min(end, round(self.now+.1, 5))
            self.a.tick(self.now)

    def amounts(self, target=b'm'):
        return [round(amount, 5) for mob, skill, amount in self.s.hit_log if mob == target]


    def test_stationary_flare(self):
        self.s.cast(Q)
        self.advance(3.5)
        self.assertEqual(self.amounts().count(270.),5)
        self.assertIn(65.,self.amounts())
        self.assertEqual(len(self.k.spots),2)
        self.assertEqual(sum('held=True' in l for l in self.s.messages),5)
        self.assertIsNone(self.k.wave)

    def test_q_continues_after_kill(self):
        self.s.monsters[b'm'] = 40.
        self.s.places[b'n'] = [0.,0.,10.]
        self.s.cast(Q)
        self.advance(4.)
        self.assertEqual(self.s.monsters[b'm'],0.)
        self.assertEqual(self.amounts(b'n').count(270.),3)

    def test_q_cooldown_and_hit_filter(self):
        self.s.cast(Q,owner='other')
        self.assertIsNone(self.k.wave)
        root=self.s.cast(Q)
        self.s.contact(root,888)
        self.s.cast(Q,root=root)
        self.s.cast(Q)
        self.assertFalse(self.s.hit_log)
        self.advance(4.)
        self.assertEqual(self.amounts().count(270.),5)

    def test_hot_hold(self):
        self.s.cast(V)
        self.advance(4.)
        self.assertEqual(self.s.combat.life['hp'],380.)
        self.assertEqual(self.s.combat.life['shield'],200.)
        self.s.cast(V)
        self.assertFalse(self.k.ignited(self.now))
        self.advance(1.)
        self.s.cast(V)
        self.assertFalse(self.k.ignited(self.now))
        self.advance(9.1)
        self.s.cast(V)
        self.assertTrue(self.k.ignited(self.now))

    def test_hot_limit(self):
        self.s.cast(V)
        self.advance(14.5)
        self.assertEqual(self.s.combat.life['hp'],100.)
        self.assertIsNone(self.k.body)
        self.advance(10.)
        self.s.combat.life['hp'] = 1.
        self.s.cast(V)
        self.advance(3.)
        self.assertEqual(self.s.combat.life['hp'],1.)

    def test_sunspot_eaten_once(self):
        self.k.spot(self.s.position,self.now)
        self.advance(.2)
        self.assertEqual(len(self.k.spots),1)
        self.s.combat.life['hp'] = 250.
        self.advance(.2)
        self.assertEqual(len(self.k.spots),0)
        self.assertEqual(self.s.combat.life['hp'],340.)
        self.advance(2.)
        self.assertEqual(self.s.combat.life['hp'],340.)

    def test_solar_kill_only_in_hot_state(self):
        self.s.monsters[b'm'] = self.s.monsters[b'n'] = 120.
        self.k.weapon(b'm',{},100.,False,'aw16t01')
        self.assertEqual(self.amounts(),[100.])
        self.s.cast(V)
        self.k.weapon(b'n',{},100.,False,'aw16t01')
        self.assertEqual(self.s.monsters[b'n'],0.)
        self.assertEqual(len(self.k.spots),1)

    def test_hammer_repeat_and_energy(self):
        self.s.cast(F)
        root=self.s.cast(SHOT)
        self.s.cast(SHOT,root=root)
        self.s.contact(root,1)
        self.s.contact(root,1)
        self.advance(1.)
        self.assertEqual(self.amounts().count(850.),1)
        self.assertEqual(self.amounts().count(140.),3)
        self.assertAlmostEqual(self.k.energy,80.)

    def test_no_hammer_in_back(self):
        self.s.yaw=3.14159
        self.s.cast(F)
        self.s.cast(SHOT)
        self.advance(.8)
        self.assertFalse(self.s.hit_log)
        self.assertFalse(self.k.spots)

    def test_held_1157(self):
        # Relative times of 3382 in second client run (one held mouse press).
        self.s.cast(F)
        self.advance(1.958)
        root=self.s.cast(SHOT,root=21)
        for delay in (0.,1.471,.769):
            self.advance(delay)
            self.s.rpc((23,{203:[[root,3382]]}))
            self.s.rpc((23,{203:[[root,3382]]}))
            self.s.contact(root,663)
        self.advance(.8)
        self.assertEqual(self.amounts().count(850.),3)
        self.assertEqual(self.amounts().count(140.),9)
        self.assertAlmostEqual(self.k.energy,100.-3.*12.-(1.958+1.471+.769+.8)*8.)

    def test_inactive_clears(self):
        self.s.cast(V)
        self.s.cast(Q)
        self.advance(1.5)
        self.s.combat.life['hp']=0.
        self.s.combat.dead=True
        self.advance(.25)
        self.assertFalse(self.k.roots)
        self.assertFalse(self.k.spots)
        self.assertFalse(self.k.body)

    def test_drive(self):
        self.assertEqual([self.a.own[k] for k in (Q,V,F)], [10,9,12])
        self.assertEqual([self.s.hero[SLOTS][k]['skillID'] for k in (51,50,3)], [Q,V,F])
        self.assertEqual(characters.relic(ROLE),'relic210')
        self.assertNotIn(1310,self.s.hero[SKILLS])
        self.s.cast(Q)
        self.advance(3.)
        self.s.cast(V)
        self.advance(3.)
        self.s.cast(F)
        self.advance(1.)
        self.s.cast(SHOT)
        self.advance(3.)
        self.assertIn(270.,self.amounts())
        self.assertIn(1105.,self.amounts())
        self.assertIn(182.,self.amounts())
        self.advance(10.)
        self.assertIsNone(self.a.form)


if __name__=='__main__':
    unittest.main(verbosity=2)
