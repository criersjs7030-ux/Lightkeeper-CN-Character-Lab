"""Isolated V40 sword preview. Exercise real targeting with synthetic receipts."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pulse as fixture
sys.path.insert(0, str(fixture.SERVER))
from echo40 import Echo40, Credit, SWORD, RESONANCE, MARK, SHOT

TARGET, OTHER = fixture.TARGET, fixture.OTHER


class Wave(unittest.TestCase):
    def setUp(self):
        fixture.Pulse.setUp(self)
        a = self.actor
        self.owners = {TARGET: object(), OTHER: object()}
        a.s.enemies = SimpleNamespace(find=self.owners.get)
        a._valid = self.owners.__contains__
        a._near = lambda *_: ()
        a.s.damage = Mock()
        echo = self.echo = a.echo40 = Echo40(a)
        echo.motion, echo.scene, echo.used = self.motion, a.scene22(), True
        echo.started, echo.trigger, echo.until = 15., 20., 24.

    def enqueue(self, code=SWORD, *, primary=True, at=17.):
        self.echo.queue.append(Credit(at, code, 80., TARGET, self.owners[TARGET], primary))

    def test_preview_keeps_queue_and_actual_target_wins_at_impact(self):
        fixture.Pulse.start(self)
        self.enqueue()
        original = tuple(self.echo.queue)
        self.echo.advance(20.70)
        self.assertEqual(len(self.path.read_bytes()), 16)
        self.echo.advance(20.72)
        data = self.path.read_bytes()
        self.assertEqual(len(data), 64)
        self.assertEqual(data[:16], fixture.HEADER.pack(fixture.MAGIC, 1842, 20.))
        self.assertEqual(data[16:40], bytes(24))
        self.assertEqual(fixture.TAIL.unpack_from(data, 40), (21., 2., 4., 4., 1))
        self.assertEqual(self.motion.serial40, 0)
        self.assertIsNone(self.echo.focus)
        self.echo.direct(OTHER)
        self.echo.advance(20.95)
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(tuple(self.echo.queue), original)
        self.actor.s.damage.assert_not_called()
        self.actor.fx.assert_not_called()
        self.echo.advance(21.)
        self.assertFalse(self.echo.queue)
        self.actor.s.damage.assert_called_once_with(OTHER, {27: [-5., 8., 9.]}, 40., weak=False, how=SWORD)
        fixture.Pulse.pulse(self, 1842, 21., (-5., 8., 9.), 1)

    def test_forecast_skips_aoe_and_other_sources_and_preserves_last_receipt(self):
        fixture.Pulse.start(self)
        self.motion.impact(20.4, OTHER, SWORD)
        receipt = self.path.read_bytes()
        self.assertEqual(len(receipt), 40)
        self.enqueue(primary=False)
        for code in (RESONANCE, MARK, SHOT, 40004):
            self.enqueue(code)
        self.motion.advance(20.9)
        self.assertEqual(self.path.read_bytes(), receipt)
        self.enqueue(at=17.125)
        self.motion.advance(20.9)
        data = self.path.read_bytes()
        self.assertEqual(data[:40], receipt)
        self.assertEqual(fixture.TAIL.unpack(data[40:]), (21.125, 2., 4., 4., 2))
        self.assertEqual(len(self.echo.queue), 6)

    def test_eye_route_never_forecasts_even_with_sword_receipt(self):
        fixture.Pulse.start(self, dawn=False)
        self.enqueue()
        self.motion.advance(20.9)
        self.assertEqual(self.path.read_bytes(), fixture.HEADER.pack(fixture.MAGIC, 1845, 20.))

    def test_invalid_position_scene_owner_and_expired_receipts(self):
        fixture.Pulse.start(self)
        self.enqueue()
        initial = self.path.read_bytes()
        for point in ((), (1., 2.), None, ("bad", 2., 3.), (0., float("nan"), 1.),
                      (1., 0., -float("inf")), (1.e6, 0., 1.)):
            with self.subTest(point=point):
                self.actor.s.places[TARGET] = point
                self.motion.advance(20.9)
                self.assertEqual(self.path.read_bytes(), initial)
        self.actor.s.places[TARGET] = (2., 3., 4.)
        self.motion.advance(21.)
        self.actor.scene22.return_value = "other"
        self.motion.advance(20.9)
        self.actor.scene22.return_value = self.echo.scene
        self.owners[TARGET] = object()
        self.motion.advance(20.9)
        self.assertEqual(self.path.read_bytes(), initial)
        self.assertEqual(len(self.echo.queue), 1)

    def test_cancel_drops_pending_wave_and_blocks_new_visual_events(self):
        fixture.Pulse.start(self)
        self.enqueue()
        self.motion.advance(20.9)
        self.assertEqual(self.path.stat().st_size, 64)
        self.echo.cancel()
        self.motion.advance(20.96)
        self.motion.impact(21., TARGET, SWORD)
        self.assertEqual(self.path.read_bytes(), fixture.HEADER.pack(fixture.MAGIC, 0, 0.))
        self.actor.fx.assert_not_called()
        self.actor.s.damage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
