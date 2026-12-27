"""Synthetic tests of the proposed 203 PvE rules. No database or client needed."""
from math import pi
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / 'server'))
from axe_rules import AxeRules, Tuning


O = (0, 0, 0)
A = {b'a': (0., 0., 4.)}
B = {**A, b'b': (1., 0., 5.)}


def keys(hits):
    return [(h.target, h.kind) for h in hits]


class TestAxe(unittest.TestCase):
    def setUp(self):
        self.r = AxeRules()

    def test_wave_range_and_height(self):
        places = {**A, 'step': (2., 2.7, 18.), 'side': (2.1, 0, 2), 'back': (0, 0, -1),
                  'above': (0, 3., 5), 'far': (0, 0, 18.01)}
        self.assertTrue(self.r.cast_q(5., O, 0.))
        self.assertFalse(self.r.tick(5.1, O, places))
        self.assertEqual(keys(self.r.tick(5.2, O, places)), [(b'a', 'wave')])
        self.assertEqual(keys(self.r.tick(5.75, O, places)), [('step', 'wave')])
        self.assertEqual(self.r.tick(5.75, O, places), [])

    def test_direction_and_pulses(self):
        self.r.cast_q(2, O, pi/2)
        places = {'east': (10, 0, 0), 'west': (-10, 0, 0)}
        hits = self.r.tick(6.5, O, places)
        self.assertEqual(keys(hits), [('east', 'wave')] + [('east', 'burn')]*4)
        self.assertEqual(sum(h.damage for h in hits), 770)
        self.assertEqual(self.r.trails, [])

    def test_crossing_trail_after_wave(self):
        self.r.cast_q(0., O, 0.)
        self.r.tick(.8, O, {})
        self.assertEqual(keys(self.r.tick(1., O, B)), [(b'a', 'burn'), (b'b', 'burn')])
        self.assertEqual(keys(self.r.tick(2., O, A)), [(b'a', 'burn')])
        self.assertEqual(self.r.trail_factor(A[b'a'], .05), (1., 1.))
        self.assertEqual(self.r.trail_factor(A[b'a'], 1.), (1.2, 1.15))
        self.assertEqual(self.r.trail_factor(A[b'a'], 4.1), (1., 1.))
        self.assertEqual(self.r.trail_factor((-3., 0., 1.), 2.), (1., 1.))

    def test_blast_centered_on_enemy(self):
        places = {**B, 'c': (0, 0, 8), 'd': (0, 0, 8.01), 'e': (3., 0., -1.)}
        hits = self.r.cast_v(0, O, 0, places)
        self.assertEqual(keys(hits), [(b'a', 'slash'), (b'a', 'blast'), (b'b', 'blast'), ('c', 'blast')])
        self.assertEqual({h.damage for h in hits}, {600.})
        self.assertFalse(self.r.cast_v(1, O, 0, places))

    def test_no_free_hit_on_missed_v(self):
        self.assertEqual(self.r.cast_v(0., O, pi, B), [])
        self.assertEqual(self.r.remaining('V', 1), 11)
        self.assertEqual(self.r.cast_v(12., O, 0., B, b'gone'), [])
        self.assertEqual(self.r.cast_v(24., O, 0., {**B, 'far': (0, 0, 15)}, 'far'), [])
        self.assertEqual(self.r.cast_v(36., O, 0., B, b'b')[0].target, b'b')

    def test_execute_only_on_ordinary_primary_below_threshold(self):
        slash, blast = self.r.cast_v(1, O, 0, A)
        self.assertEqual(self.r.amount(slash, 2499, 10000, normal=True), 2499)
        self.assertEqual(self.r.amount(slash, 2500, 10000, normal=True), 600.)
        self.assertEqual(self.r.amount(slash, 2000, 10000, normal=False), 600.)
        self.assertEqual(self.r.amount(blast, 2000, 10000, normal=True), 600.)
        self.assertEqual(self.r.amount(slash, 2000, None, normal=True), 600.)

    def test_warhorn_and_independent_refunds(self):
        self.r.cast_q(0, O, 0)
        v = self.r.cast_v(0, O, 0, B)
        q = self.r.tick(.5, O, B)
        self.assertEqual(self.r.confirm(q[0], .5), 30.)
        self.assertEqual(self.r.remaining('Q', .5), 11.5)
        self.assertEqual(self.r.confirm(q[1], .5, True), 30.)
        self.assertEqual(self.r.confirm(q[1], .5, True), 0.)
        self.assertEqual(self.r.remaining('Q', .5), 8.5)
        self.assertEqual(self.r.remaining('V', .5), 11.5)
        for hit in (v[0], v[-1]):
            self.assertEqual(self.r.confirm(hit, .5, True), 30.)
        self.assertEqual(self.r.remaining('V', .5), 5.5)
        self.assertEqual(self.r.remaining('Q', .5), 8.5)

    def test_charge_refund_stops_at_full(self):
        self.r.cast_q(0., O, 0.)
        places = {n: (0., 0., 5.) for n in range(7)}
        for hit in self.r.tick(.25, O, places):
            self.r.confirm(hit, .25, True)
        self.assertEqual(self.r.remaining('Q', .25), 0)
        self.assertTrue(self.r.cast_q(.25, O, 0.))
        self.assertFalse(self.r.cast_q(.25, O, 0.))

    def test_super_tracks_owner_and_expires(self):
        self.assertTrue(self.r.cast_f(30.))
        self.assertFalse(self.r.cast_q(30.1, O, 0))
        self.assertFalse(self.r.cast_v(30.1, O, 0, A))
        self.assertEqual(self.r.tick(30.4, O, A), [])
        self.assertAlmostEqual(self.r.energy, 96.)
        self.assertEqual(keys(self.r.tick(30.5, O, A)), [(b'a', 'vortex')])
        self.assertEqual(self.r.tick(31., (20, 0, 0), A), [])
        self.assertEqual(len(self.r.tick(48., O, A)), 18)
        self.assertFalse(self.r.active)
        self.assertEqual(self.r.energy, 0)
        self.assertFalse(self.r.cast_f(48.))
        self.assertTrue(self.r.cast_f(95.))
        self.r.end_f()
        self.assertFalse(self.r.active)
        self.assertEqual(self.r.remaining('F', 96.), 64)

    def test_boost_and_kill_energy(self):
        self.r.cast_f(0.)
        hits = self.r.tick(.5, O, B, boost=True)
        self.assertEqual(self.r.energy, 90.)
        self.assertEqual(self.r.confirm(hits[0], .5, True), 30.)
        self.assertEqual(self.r.energy, 98.)
        self.r.confirm(hits[1], .5, True)
        self.assertEqual(self.r.energy, 100.)
        self.assertEqual(len(self.r.tick(1.5, O, A, boost=False)), 2)
        self.assertEqual(self.r.energy, 90.)
        self.assertEqual(len(self.r.tick(7., O, A, boost=True)), 9)
        self.assertFalse(self.r.active)
        self.r.on_kill(7.)
        self.assertEqual(self.r.energy, 0.)

    def test_burn_kill_during_super(self):
        self.r.cast_q(0., O, 0)
        self.r.cast_f(.1)
        burn = next(h for h in self.r.tick(1.1, O, A) if h.kind == 'burn')
        self.r.confirm(burn, 1.1, killed=True)
        self.assertAlmostEqual(self.r.remaining('Q', 1.1), 7.9)
        self.assertEqual(self.r.energy, 98.)

    def test_bullet_segment_must_cross_vortex(self):
        origin = (-10., 0., 0.)
        self.assertEqual(self.r.projectile_factor(origin, O, O), 1.)
        self.r.cast_f(0.)
        self.assertEqual(self.r.projectile_factor(origin, O, O), .6)
        self.assertEqual(self.r.projectile_factor(origin, (10, 0, 0), O), .6)
        self.assertEqual(self.r.projectile_factor(origin, (-8, 0, 0), O), 1.)
        self.assertEqual(self.r.projectile_factor(origin, O, (0., 7., 0.)), 1.)
        self.assertEqual(self.r.projectile_factor(None, O, O), 1.)
        self.assertEqual(self.r.projectile_factor(O, O, O), 1.)

    def test_custom_numbers_and_reset(self):
        r = AxeRules(Tuning(q_cd=9., v_self_blast=False, f_energy=60., f_period=.25))
        r.cast_q(0, O, 0)
        self.assertEqual(r.remaining('Q', 1), 8)
        self.assertEqual(len(r.cast_v(0, O, 0, A)), 1)
        r.cast_f(0.)
        self.assertEqual(len(r.tick(.25, O, A)), 2)
        r.reset()
        self.assertEqual(r.trails, [])
        self.assertFalse(r.active)
        self.assertTrue(all(r.remaining(k, 1.) == 0 for k in 'QVF'))
        self.assertEqual(r.tick(5, O, A), [])

    def test_reject_invalid_samples(self):
        self.assertFalse(self.r.cast_q(0., None, 0.))
        self.assertFalse(self.r.cast_q(0., O, float('nan')))
        self.assertEqual(self.r.cast_v(0., O, 0., {'invalid': None}), [])
        for fields in (dict(q_speed=0.), dict(f_period=0.), dict(f_reduction=1.5),
                       dict(f_boost_drain=1.), dict(burn_period=0.)):
            with self.assertRaises(ValueError):
                Tuning(**fields)


if __name__ == '__main__':
    unittest.main(verbosity=2)
