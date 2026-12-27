"""Exercise the isolated 303 SkillLite adapter with synthetic battle events.

No sockets, game, or user data. Only the copied practice tables are loaded.
Use the same event ordering as a player command, including repeated contacts
from the borrowed skill, then inspect HP and the outgoing property updates.
"""
from copy import deepcopy
from itertools import count
import os
import math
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
    import gold



ROLE = 'h212'
Q, V, F, SHOT = 1895, 1652, 385, 371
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
        self.assertIsInstance(self.k, gold.GoldKit)
        self.a.tick(self.now)

    def advance(self, seconds):
        end = round(self.now + seconds, 5)
        while self.now < end:
            self.now = min(end, round(self.now+.1, 5))
            self.a.tick(self.now)

    def amounts(self, target=b'm'):
        return [round(amount, 5) for mob, skill, amount in self.s.hit_log if mob == target]

    def test_slots(self):
        self.assertEqual({k:self.a.own[k] for k in (Q,V,F)}, {Q:10,V:9,F:12})
        for k,(slot,cd,full) in gold.SLOTS.items():
            row=self.s.hero[SLOTS][slot]
            self.assertEqual(row['skillID'], k)
            self.assertAlmostEqual(row['rateData']['base']['rate'],full/cd)

    def test_dodge(self):
        ammo=self.s.ammo[self.s.slot]
        ammo[2:]=[10,5]
        self.s.cast(Q)
        self.assertEqual(ammo[2:],[15,0])
        ammo[3]=20
        self.s.cast(Q)
        self.assertEqual(ammo[2:],[15,20])
        self.advance(8.1)
        self.s.cast(Q)
        self.assertEqual(ammo[2:],[32,3])

    def test_dodge_super(self):
        self.s.cast(F)
        root=self.s.cast(SHOT)
        self.s.contact(root,189)
        self.advance(2.)
        before=self.a.until
        self.assertEqual(self.k.chamber,5)
        self.s.cast(Q)
        self.assertEqual(self.k.chamber,6)
        self.assertAlmostEqual(self.a.until,before+1.5)

    def test_bees_contact(self):
        root=self.s.cast(V)
        self.s.contact(root,1028)
        self.advance(4.)
        self.assertEqual(self.amounts(),[155.]*3)
        self.assertEqual(self.amounts(b'n'),[155.]*3)
        self.assertEqual(set(self.k.marks),set(self.s.places))
        self.advance(8.)
        self.assertFalse(self.k.marks)

    def test_delayed_follow(self):
        self.s.places[b'n']=[10.,0.,9.]
        self.s.places[b'm']=[0.,0.,23.]
        self.s.cast(V)
        self.s.places[b'm']=[0.,0.,1.]
        self.advance(1.6)
        self.assertFalse(self.s.hit_log)
        self.s.places[b'm']=[0.,0.,20.]
        self.advance(2.5)
        self.assertEqual(len(self.amounts()),6)

    def test_grenade_expiry(self):
        self.s.cast(V)
        for p in self.s.places.values():
            p[0]=24.
        self.advance(5.2)
        self.s.places[b'm'][0]=0.
        self.advance(.4)
        self.assertFalse(self.s.hit_log)

    def test_kill_refund_and_explosion(self):
        self.s.cast(V)
        self.advance(2.5)
        self.s.cast(Q)
        self.s.cast(F)
        self.s.monsters[b'm']=400.
        root=self.s.cast(SHOT)
        self.s.contact(root,189)
        self.assertEqual(self.s.monsters[b'm'],0.)
        self.assertEqual(self.amounts(b'n')[-1],500.)
        self.assertEqual(self.k.ready[Q],self.now)
        self.assertEqual(self.k.chamber,6)
        self.assertEqual(self.s.strikes.kills,1)

    def test_shot_weak(self):
        self.s.cast(F)
        with patch('combat.weak_spots',return_value={'b21':dict(isWeak=True)}):
            self.s.contact(self.s.cast(SHOT),189)
        self.assertEqual(self.amounts(),[3125.])

    def test_no_contact_fallback(self):
        self.s.cast(F)
        root=self.s.cast(SHOT)
        self.advance(.7)
        self.s.contact(root,189)
        self.assertEqual(self.amounts(),[1250.])
        self.s.yaw=math.pi
        self.s.cast(SHOT)
        self.advance(.7)
        self.assertEqual(self.amounts(),[1250.])
        self.assertEqual(self.k.chamber,4)

    def test_magazine(self):
        self.s.cast(F)
        for i in range(8):
            self.s.contact(self.s.cast(SHOT),189)
        self.assertEqual(self.amounts(),[1250.]*6)
        self.assertEqual(self.k.chamber,0)
        self.advance(13.1)
        self.assertFalse(self.k.golden)
        self.assertIsNone(self.a.form)

    def test_critical_recovery(self):
        self.s.combat.life['hp']=100.
        self.s.combat.hurt=self.now
        self.s.monsters[b'm']=2.
        self.s.fire()
        self.assertLess(self.s.combat.hurt,self.now-4.)
        self.assertEqual(self.k.recover,self.now+10.)

    def test_reset(self):
        self.s.cast(V)
        self.advance(.5)
        self.k.reset()
        self.advance(4.)
        self.assertFalse(self.s.hit_log)

if __name__=='__main__':
    unittest.main(verbosity=2)
