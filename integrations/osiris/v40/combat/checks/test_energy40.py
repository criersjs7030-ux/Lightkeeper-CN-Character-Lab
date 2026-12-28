"""V40 in-memory combat tests, no HUD, client or save writes."""
import os, sys, unittest
from pathlib import Path
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S))
os.environ["H113_TALENTS40"]="1"
from core20 import exercise
from lab import Lab, MOB
import talents38
assert talents38.ECHO


class Cycle40(unittest.TestCase):
    def test_dawn_recovery_without_defense(self):
        for rank in (2,3,5):
            with self.subTest(rank=rank),exercise(gear=False,talents=rank) as l:
                l.a.change(-160,"fixture",l.now)
                l.bird()
                l.input(171)
                l.at(5.)
                self.assertEqual(l.a.energy,15 if rank==2 else 25)
                l.s.abilities.leave()
                l.at(6.)
                self.assertEqual(l.a.energy,18 if rank==2 else 28)

    def test_eye_credits_tenth_second_even_on_late_frame(self):
        for step in (.02, 2.3, 14.):
            for rank in (2,3):
                with self.subTest(rank=rank,step=step),exercise(gear=False,talents=rank) as l:
                    l.a.change(-160,"fixture",l.now)
                    l.pair("qv")
                    l.input(171)
                    self.assertTrue(l.a.eye27.active(l.now))
                    l.at(12.,step=step)
                    self.assertFalse(l.a.eye27.active(l.now))
                    self.assertEqual(l.a.energy,36 if rank==2 else 56)
                    # Shots after expiry cannot inherit the last regen pulse.
                    l.gun("body")
                    self.assertEqual(l.a.energy,38 if rank==2 else 58)

    def test_eye_precision_and_mark_values_no_overlap(self):
        for rank in (2,3):
            for support in ((),("vq",),("vv",),("vv","vq")):
                with self.subTest(rank=rank,support=support),exercise(gear=False,talents=rank) as l:
                    for pp in support:l.pair(pp)
                    l.mark()
                    l.a.change(5-l.a.energy,"fixture",l.now)
                    l.input(171)
                    amount=2 if rank==2 else 4
                    for i in range(6):
                        before=l.a.energy
                        l.gun('body')
                        self.assertEqual(l.a.energy-before,amount*(3 if i<5 else 2))
                    before=l.a.energy
                    l.at(1.)
                    self.assertEqual(l.a.energy-before,3 if rank==2 else 5)

    def test_unboosted_pursuits(self):
        for rank in (2,3):
            for support in ((),("vq",),("vv",),("vv","vq")):
                for part in ("body","head"):
                    with self.subTest(rank=rank,support=support,part=part):
                        l=Lab(talents=rank,distance=15.)
                        for pp in support:l.pair(pp)
                        l.a.grant_reckoning30(1842,1)
                        l.gun(part)
                        l.advance(1.)
                        self.assertEqual(l.sum(824),2000.)

    def test_blade_credit_once_and_independent_of_dawn_power(self):
        for rank in (2,3,5):
            with self.subTest(rank=rank),exercise(gear=False,talents=rank) as l:
                l.bird()
                l.input(171)
                d=l.a.dawn23
                self.assertTrue(d.launch(901,l.now))
                self.assertEqual(l.a.energy,160)
                d.hit(902,1,l.now)
                self.assertEqual(l.a.energy,160)
                d.hit(901,1,l.now)
                d.hit(901,1,l.now)
                self.assertEqual(l.a.energy,160 if rank==2 else 164)
                self.assertEqual(d.energy,282 if rank<5 else 291)
                self.assertEqual(d.refunded,0 if rank<5 else 9)

    def test_cap_and_no_law_projection(self):
        with exercise(gear=False,talents=6) as l:
            l.bird()
            l.input(171)
            d=l.a.dawn23
            l.a.change(198-l.a.energy,'fixture',l.now)
            self.assertTrue(d.launch(1001,l.now))
            d.hit(1001,1,l.now)
            self.assertEqual(l.a.energy,200)
            l.a.change(-140,'fixture',l.now)
            l.a.add_law20(10,l.now)
            self.assertEqual(l.a.energy,60)


if __name__=='__main__':
    unittest.main()
