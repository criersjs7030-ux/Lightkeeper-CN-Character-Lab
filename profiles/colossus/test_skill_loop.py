"""Fast isolated Colossus combat checks. Never start a client."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
import itertools
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'server'))
tmp = tempfile.TemporaryDirectory()
os.environ['DRGATE_DB'] = str(Path(tmp.name)/'unittest.json')
import gate, abilities, redwolf, enemies


class Skills(unittest.TestCase):
    def setUp(self):
        self.s = s = SimpleNamespace(avatar_id=b'tester', guids={b'tester':1}, parts={},
            monsters={b'boss': 16825}, log=Mock(), set_attr=Mock(), set_props=Mock(),
            entity_call=Mock(), damage=Mock(), settled=True, arrived=True,
            characters=SimpleNamespace(role="h30801"), combat=SimpleNamespace(dead=False, numbers=itertools.count(1)))
        def damage(target, hit, amount, how=None):
            s.monsters[target] = max(0., s.monsters[target] - amount)
        s.damage.side_effect = damage
        self.a = a = abilities.Abilities(s)
        s.abilities = a
        self.r = a.red
        a.first('h30801','o3949')
        self.e = self.r.event

    def hit(self, cid):
        self.e(3, {1:cid, 16:[{21:'boss', 27:[0,0,0]}]})

    def test_invalid_and_duplicate(self):
        self.r.energy = 0.
        self.hit(250)
        self.e(2, {1:3, 11:537, 3:0})
        self.hit(3)
        self.assertFalse(self.s.damage.called)
        self.e(1, {1:5, 10:3123})
        for cid in (7,9):
            self.e(2, {1:cid, 11:537, 3:5})
            self.hit(cid)
            self.hit(cid)
        self.assertEqual(self.r.energy, 16)
        self.assertEqual(self.s.damage.call_count, 2)
        self.s.damage.side_effect = None
        self.e(2, {1:11, 11:537, 3:5})
        self.hit(11)
        self.assertEqual(self.r.energy, 16)

    def test_form(self):
        import time
        now = time.monotonic()
        self.r.tick(now)
        self.r.tick(now+1)
        self.r.tick(now+2)
        self.assertEqual(set(self.r.contexts),{554,567})
        self.assertIn((b'tester',192),self.r.buffs)
        self.e(1,{1:1,10:3120})
        self.assertEqual(self.a.form['TransformID'],10021)
        self.assertEqual(self.r.energy,0)
        self.assertTrue(self.r.begin(3122,now))
        self.assertFalse(self.r.begin(3122,now+4))
        self.assertTrue(self.r.begin(3122,now+5.5))
        self.a.leave()
        self.r.tick(now+16)
        self.assertFalse(self.r.melee)
        self.assertFalse(self.r.begin(3120,now+17))
        self.assertNotIn((b'tester',675), self.r.buffs)
        self.assertEqual(self.a.known['Slot_slotData'][10]['skillID'],567)
        self.r.fill(100)
        self.assertTrue(self.r.begin(3120,now+18))

    def test_guard_chain(self):
        import time
        now = time.monotonic()
        enemy = SimpleNamespace(prefab_id=redwolf.BOSS, eid=b'boss')
        self.r.energy = 0.
        self.e(1, {1:1,10:487})
        self.assertFalse(self.r.defend(enemy,'MS_Centurion_M10_02',now))
        self.assertTrue(self.r.defend(enemy,'MS_Centurion_M10_04',now+.1))
        self.assertEqual(self.r.energy,100)
        self.assertFalse(self.r.defend(enemy,'MS_Centurion_M10_05',now+2))
        self.e(1, {1:3,10:547})
        for cid, spell in ((5,366),(7,365),(9,362)):
            self.e(2,{1:cid,3:cid-2,11:spell})
            self.hit(cid)
            self.hit(cid)
            self.e(11,{1:cid})
        self.s.damage.assert_called_once()
        self.assertEqual(self.s.damage.call_args.kwargs['how'],547)
        self.r.reset()
        self.assertFalse(self.r.buffs)

    def test_story_shield(self):
        bank = enemies.Enemies(self.s)
        bank.m10shield = 16825 * 9. / 97.
        boss = SimpleNamespace(prefab_id=redwolf.BOSS, eid=b'boss')
        self.assertTrue(bank.blocked(boss, 10000, 3123))
        self.assertEqual(bank.m10shield, 1)
        self.assertFalse(bank.blocked(boss, 1460, 3122))
        self.assertEqual(bank.m10shield, 0)
        self.assertFalse(bank.blocked(boss, 128, 3123))


if __name__ == "__main__":
    unittest.main(verbosity=2)
