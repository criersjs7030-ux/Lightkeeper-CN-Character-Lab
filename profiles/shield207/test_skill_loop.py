"""Exercise the isolated shield 207 SkillLite adapter with synthetic battle events.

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
    import shield
from shield import Q,V,F,MELEE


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
        self.assertIsInstance(self.k, shield.ShieldKit)
        self.a.tick(self.now)

    def advance(self, seconds):
        end = round(self.now + seconds, 5)
        while self.now < end:
            self.now = min(end, round(self.now+.1, 5))
            self.a.tick(self.now)

    def amounts(self, target=b'm'):
        return [round(amount, 5) for mob, skill, amount in self.s.hit_log if mob == target]

    def test_slots(self):
        self.assertEqual([self.a.own[k] for k in (Q,V,F)], [10,9,12])
        self.assertNotIn(1792,self.s.hero[SKILLS])
        self.assertEqual(self.s.hero[SLOTS][50]['skillID'],Q)

    def test_shield(self):
        self.s.cast(Q)
        gun=NS(gun=NS(skill=9),pos=[0.,0.,3.])
        self.assertEqual(self.k.absorb(30.,gun,9),0.)
        gun.pos=[0.,0.,-3.]
        self.assertEqual(self.k.absorb(30.,gun,9),30.)
        gun.pos=[0.,0.,3.]
        self.assertEqual(self.k.absorb(30.,gun,99),30.)
        self.s.cast(Q)
        self.assertEqual(self.k.absorb(30.,gun,9),30.)

    def test_crossing(self):
        self.s.cast(Q)
        self.s.places[b'm'][2]=1.
        self.advance(.8)
        self.assertEqual(self.amounts(),[400.])
        self.s.places[b'm'][2]=4.
        self.advance(.1)
        self.s.places[b'm'][2]=2.
        self.advance(.5)
        self.assertEqual(self.amounts(),[400.]*2)

    def test_bash(self):
        root=self.s.cast(V)
        self.s.contact(root,90)
        self.advance(.7)
        self.assertEqual(self.amounts(),[780.])
        self.assertEqual(self.amounts(b'n'),[780.])
        self.assertTrue(self.k.suppressed(b'm',self.now))
        self.advance(2.)
        self.assertFalse(self.k.suppressed(b'm',self.now))

    def test_super(self):
        self.s.cast(F)
        self.s.cast(MELEE)
        self.assertEqual(self.amounts(),[650.])
        self.advance(.6)
        self.s.cast(MELEE)
        self.advance(.6)
        self.s.cast(MELEE)
        self.assertEqual(self.amounts(),[650.,790.,1050.])
        self.s.cast(V)
        self.advance(.6)
        self.assertEqual(self.amounts()[-1],820.)
        self.assertEqual(self.amounts(b'n')[-1],820.)
        self.advance(20.)
        self.assertFalse(self.k.super)
        self.assertIsNone(self.a.form)

    def test_repeated_swing_events(self):
        # One skill start can cover an entire sequence. The first event
        # coincides with the button press and must not cause double damage.
        self.s.cast(F)
        root=self.s.cast(MELEE)
        for delta in (0., 1.32, .72):
            self.advance(delta)
            self.s.rpc((23,{203:[[root,1858]]}))
        self.s.rpc((23,{203:[[root,1878]]}))
        self.assertEqual(self.amounts(), [650.,790.,1050.])

    def test_direct_bash_precedes_fallback(self):
        root=self.s.cast(V)
        self.s.contact(root,946,(b'n',))
        self.assertTrue(self.k.suppressed(b'n',self.now))
        self.s.contact(root,947,(b'n',))
        self.advance(.6)
        self.assertEqual(self.amounts(),[780.])
        self.assertEqual(self.amounts(b'n'),[780.])

    def test_extra_drain(self):
        self.s.cast(F)
        self.s.cast(Q)
        self.advance(1.)
        self.assertAlmostEqual(self.k.energy,100.-100./14.-5.)
        self.s.cast(Q)
        self.advance(1.)
        self.assertAlmostEqual(self.k.energy,100.-200./14.-5.)

    def test_reset(self):
        self.s.cast(Q)
        self.s.cast(V)
        self.k.reset()
        self.advance(.6)
        self.assertFalse(self.k.wall)
        self.assertFalse(self.s.hit_log)

    def test_pickup(self):
        self.s.monsters[b'm']=300.
        self.s.cast(V)
        self.advance(.6)
        self.assertFalse(self.k.blue)
        self.s.position=(0.,0.,2.)
        self.advance(.2)
        self.assertEqual(self.k.blue,150.)
        self.assertEqual(self.k.absorb(30.),0.)
        self.advance(7.1)
        self.assertEqual(self.k.blue,0.)

if __name__=='__main__':
    unittest.main(verbosity=2)
