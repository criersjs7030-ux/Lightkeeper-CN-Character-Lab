"""Offline integration checks for the Horus CN profile.

Run with the bundled Python and -I -B. Incoming player RPCs and the clock
are simulated. The profile's data, slot builder, combat code and ability
handlers are used directly. No game, listener or save file is opened.
Numbers below describe this local build, not retail game balance.
"""
import collections
import itertools
from pathlib import Path
import sys
import unittest
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock

sys.dont_write_bytecode = True
import os
import tempfile

PROFILE = Path(__file__).resolve().parent
for key in tuple(os.environ):
    if key.startswith("DRGATE_"):
        del os.environ[key]
_scratch = tempfile.TemporaryDirectory(prefix="character-test-")
os.environ["DRGATE_DB"] = str(Path(_scratch.name) / "test.json")
sys.path.insert(0, str(PROFILE / 'server'))
import gate  # Initialize the local server modules in their regular order.
import abilities
import combat
import horus
import prologue

GUN = 'aw03c01'
HP = 100_000.


class Arena(prologue.Prologue):
    """One avatar and two high-HP enemies standing in front of it."""
    def __init__(self):
        self.prologue_init()
        self.avatar_id, self.avatar = b'p', {}
        self.guids, self.in_space, self.people = {self.avatar_id: 1, b'm': 2, b'n': 3}, {}, set()
        self.arrived, self.position, self.yaw = True, (0., 0., 0.), 0.
        self.characters, self.sparrow = NS(role='h113'), NS(eid=b'sparrow')
        self.slot = 'main'
        self.ammo[self.slot] = ['w', GUN, 200, 200]
        self.monsters.update({b'm': HP, b'n': HP})
        self.places.update({b'm': [0., 0., 2.], b'n': [1., 0., 2.]})
        self.npcs = {k: NS(eid=k, prefab_id=1, immune=False, pos=p, bursts=False)
                     for k, p in self.places.items()}
        self.enemies = NS(find=self.npcs.get)
        self.bounties = NS(super=0, hit=lambda *args: None)
        self.strikes = NS(counts=collections.Counter(), dealt=lambda *args: None)
        self.calls, self.messages = [], []
        self.log = self.messages.append
        self.combat = combat.Combat(self)
        self.combat.full = dict(hp=500., shield=200.)
        self.combat.life = dict(hp=100., shield=0.)
        # The base gun hit is one HP, before the profile's own bonuses.
        self.combat.strength = self.strength
        self.abilities = abilities.Abilities(self)
        self.loadout = self.abilities.first('h113', GUN)
        self.ids = itertools.count(101, 20)

    @staticmethod
    def strength(mine, explosion, prefab_id, hit, share=1., force_weak=False):
        return 1., not explosion and bool(force_weak or hit.get(40))

    def record(self, *args, **kwargs):
        self.calls.append(deepcopy((args, kwargs)))

    set_attr = set_props = entity_call = call = record

    def send(self, *events, owner='p'):
        packet = [[owner, *events[0]], *events[1:]]
        self.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.avatar_id, packet)

    def activate(self, skill, *, root=None, owner='p'):
        root = next(self.ids) if root is None else root
        self.send((1, {1: root, 10: skill}), (5, {1: root, 57: 3}), owner=owner)
        return root

    def spell(self, parent, spell, extra=None):
        cid = parent + 2
        self.send((2, {1: cid, 3: parent, 11: spell, **(extra or {})}))
        return cid

    def hit(self, cid, target=b'm', *, owner='p', weak=False, part=None):
        hit = {21: target.decode(), 27: list(self.places[target]), 40: weak}
        if part is not None or weak:
            hit[26] = part if part is not None else 'head'
        self.send((3, {1: cid, 71: 1, 16: [hit]}), owner=owner)

    def fire(self, target=b'm', *, weak=False, part=None):
        root = next(self.ids)
        self.send((1, {1: root}), (5, {1: root, 57: 1}),
                  (5, {1: root, 57: 3, 210: root}),
                  (2, {1: root + 2, 3: root, 14: 1201}))
        self.hit(root + 2, target, weak=weak, part=part)
        return root + 2

    def hints(self, target=b'm'):
        return [(amount, info[prologue.KEY_HIT_WEAK]) for args, _ in self.calls
                if args and args[0] == 'Behavior.ShowDamageHintList'
                for eid, info, amount in args[1] if eid == target.decode()]



class Grounded(Arena):
    landed=True

class TestAir(unittest.TestCase):
    def setUp(self):
        self.t=1000.
        clock=patch('time.monotonic',side_effect=lambda:self.t)
        clock.start()
        self.addCleanup(clock.stop)
        self.s=Grounded()
        self.a=self.s.abilities.horus
        self.assertIsInstance(self.a,horus.AirKit)
        self.advance(0.)
    def advance(self,dt):
        self.t+=dt
        self.s.abilities.tick(self.t)
    def jump(self):
        self.s.landed=False
        self.advance(.1)
    def land(self):
        self.s.landed=True
        with patch("asyncio.get_running_loop", return_value=Mock()):
            self.s.touch_ground()
        self.advance(.1)
    def test_air_only(self):
        self.s.activate(horus.HOVER)
        self.assertFalse(self.a.hover)
        self.jump()
        self.s.activate(horus.HOVER)
        self.assertTrue(self.a.hover)
        self.assertEqual(self.s.abilities.known['SkillLite_skillData'][horus.DIVE]['button'],10)
    def test_precision_and_reserves(self):
        self.s.ammo['main'][2:]=[10,120]
        self.s.activate(horus.EYE)
        self.assertFalse(self.s.abilities.form)
        self.s.fire()
        self.assertEqual(self.s.hints()[-1],(1.,False))
        self.jump()
        c=self.s.fire()
        self.s.hit(c)
        self.assertEqual(len(self.s.hints()),2)
        self.assertEqual(self.s.hints()[-1],(1.25,True))
        self.assertEqual(self.a.energy,5)
        self.advance(1.)
        self.assertEqual(sum(self.s.ammo['main'][2:]),128)
        self.advance(11.)
        self.s.fire()
        self.assertFalse(self.s.hints()[-1][1])
    def test_dive(self):
        self.jump()
        self.s.activate(horus.HOVER)
        end=self.a.air_end
        self.s.fire(weak=True)
        self.s.activate(horus.DIVE)
        self.assertEqual(self.s.combat.life['hp'],100.)
        self.land()
        self.assertEqual(self.s.combat.life['hp'],110.)
        self.assertEqual(self.a.energy,0)
        self.jump()
        self.s.activate(horus.HOVER)
        self.assertEqual(self.a.air_end,end)
        self.advance(8)
        self.assertFalse(self.a.hover)
        self.assertAlmostEqual(self.a.air_ready,end+10)
        self.assertIsNone(self.a.resolve(horus.HOVER,500))
    def test_kill(self):
        self.jump()
        self.s.activate(horus.HOVER)
        prev=self.a.air_end
        self.s.monsters[b'm']=.25
        self.s.strikes.kills=0
        self.s.race=self.s.rewards=Mock()
        self.s.npcs[b'm'].bursts=False
        with patch('asyncio.get_running_loop',return_value=Mock()):
            self.s.fire(weak=True)
        self.assertEqual(self.a.air_end-prev,1.5)
        self.assertEqual(self.a.energy,15)
    def test_sun(self):
        self.a.alter(40,'seed')
        cid=self.s.activate(horus.FLARE)
        e=self.s.spell(cid,1018)
        self.s.hit(e)
        self.s.hit(e)
        self.assertEqual(self.a.zone[1],5)
        self.assertEqual(self.a.energy,0)
        self.assertEqual(self.a.move_factor(b'n'),.7)
        self.s.fire()
        self.assertAlmostEqual(self.s.hints()[-1][0],1.2)
        self.s.places[b'n'][0]=7
        self.advance(5.2)
        self.assertEqual(len(self.s.hints()),6)
        self.assertEqual(self.s.hints(b'n'),[])
        self.assertEqual(self.a.move_factor(b'm'),1.)
    def test_fireball_above_ground(self):
        self.s.places[b'm'][1]=6
        cid=self.s.activate(horus.FLARE)
        e=self.s.spell(cid,1018)
        self.s.hit(e)
        self.assertIsNone(self.a.zone)
        self.assertEqual(len(self.s.hints()),1)
    def test_end(self):
        self.a.alter(50,'seed')
        self.s.activate(horus.EYE)
        self.assertEqual(self.a.eye_end-self.t,15)
        self.s.combat.dead=True
        self.advance(.2)
        self.assertFalse(self.a.eye_end)
        self.assertEqual(self.a.energy,0)

if __name__=='__main__':unittest.main(verbosity=2)
