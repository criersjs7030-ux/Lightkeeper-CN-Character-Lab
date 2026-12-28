"""Test isolated client inputs and confirmed receipts, including cancellation and retargeting."""
import os,sys,unittest
from pathlib import Path
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S))
os.environ['H113_TALENTS40']='1'
from lab import Lab,MOB
NORMAL, THIRD, BLADE = 1178, 1181, 2203
def fire(l, spell=NORMAL, *, hit=True, press=None):
    parent=l.input(BLADE) if press is None else press
    child=l.spell(parent,spell)
    if hit:l.hit(child)
    return child
import echo_input40 as pc
import status22
from echo40 import SWORD,RESONANCE,SHOT,MARK

ALT=b'alternate'

def start(dawn=True,rank=6):
    l=Lab(talents=rank,traits=0)
    if dawn:
        r,p=l.bird()
        l.hit(p)
    else:l.mark()
    l.advance(.2)
    l.input(171)
    l.advance(.5)
    return l
def press(l):
    return pc.accept(l.a,l.now,pc.intent(1842 if l.a.super_on() else 1845,l.now))

class Replay(unittest.TestCase):
    def test_no_empty_or_early_or_duplicate(self):
        for rank in (5,6):
            l=start(rank=rank)
            self.assertFalse(press(l))
            l.advance(.04)
            fire(l)
            l.advance(.05)
            self.assertEqual(press(l),rank==6)
            l.advance(.05)
            self.assertFalse(press(l))
            if rank==6:
                self.assertIn(3123,status22.active_rows(l.a,l.now))
                self.assertFalse(status22.active_rows(l.a,l.now)[3123][-1])
            l.advance(4.1)
            self.assertEqual(l.sum(SWORD)>0,rank==6)
            self.assertNotIn(3123,status22.active_rows(l.a,l.now))
            self.assertFalse(press(l))
    def test_window_and_retarget(self):
        l=start()
        fire(l)
        l.advance(4.05)
        self.assertFalse(press(l))
        l.advance(.1)
        fire(l)
        l.spawn(ALT,(12.,0.,.5),1e8)
        l.advance(.05)
        l.s.yaw=1.53
        self.assertTrue(press(l))
        l.leave()
        l.advance(3.87)
        self.assertFalse(l.sum(SWORD))
        l.advance(.1)
        self.assertTrue(l.sum(SWORD,target=ALT))
        self.assertTrue(l.sum(RESONANCE,target=ALT))
        self.assertFalse(l.sum(SWORD,target=MOB))
    def test_cancel_when_owner_or_practice_changes(self):
        for kind in ['inactive','scene','reset','immune','recycled']:
            l=start(False)
            l.gun('head')
            l.advance(.03)
            self.assertTrue(press(l))
            if kind=='inactive':l.s.characters.role='h104'
            if kind=='scene':l.s.space_id='new'
            if kind=='reset':l.a.reset()
            if kind=='immune':l.s.enemies.find(MOB).immune=True
            if kind=='recycled':l.spawn(MOB,(.45,0.,7.4),1e8)
            l.advance(4.2)
            self.assertEqual(l.sum(SHOT)+l.sum(MARK),0.,kind)
    def test_per_attack_and_no_loop(self):
        l=start(False)
        for _ in range(3):
            l.gun('head')
            l.advance(.32)
        self.assertEqual(l.sum(40004),4500)
        self.assertEqual(l.a._weak_charges[MOB],3)
        self.assertTrue(press(l))
        l.advance(4.15)
        self.assertEqual(l.sum(40004),4500)
        self.assertEqual(l.a._weak_charges[MOB],3)
        self.assertEqual(l.sum(MARK),.5*l.sum(33001))
        self.assertEqual(len([x for x in l.damage if x['how']==SHOT]),3)
        self.assertEqual(l.a._law_count20,0)
        self.assertFalse(l.a.law20(l.now))
    def test_splash_does_not_collapse_onto_primary(self):
        l=start()
        l.spawn(ALT,(1.,0.,l.s.places[MOB][-1]),1e8)
        fire(l)
        l.advance(.1)
        self.assertTrue(press(l))
        l.s.monsters[ALT]=0
        l.advance(4.2)
        self.assertAlmostEqual(l.sum(SWORD),.5*l.sum(2203,target=MOB))
    def test_full_combo(self):
        for rank in (3,4):
            l=start(rank=rank)
            for kind in (NORMAL,NORMAL,THIRD):
                fire(l,kind)
                l.advance(.31)
            last=[h for h in l.damage if h['how']==2203][-1]
            self.assertAlmostEqual(last['amount'],3840*(2.8 if rank==4 else 1))
            r=[h for h in l.damage if h['how']==33003][-1]
            self.assertAlmostEqual(r['amount'],260*10*(1+.19*3)*(2 if rank==4 else 1))

if __name__=='__main__':unittest.main()
