"""V40 pose-clock and pulse contract. No live profile, renderer, or network."""
import importlib.util
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SERVER = Path(__file__).resolve().parent / "server"
HEADER = struct.Struct("<IId")
TAIL = struct.Struct("<d3fI")
MAGIC = 0x45433430
T0 = 20.
TARGET, OTHER = b"main", b"second"


class Pulse(unittest.TestCase):
    def setUp(self):
        sandbox = self.enterContext(tempfile.TemporaryDirectory(prefix="h113-pulse-"))
        home = Path(sandbox).resolve() / "play_avatar16"
        server = home / "server_hand23"
        server.mkdir(parents=True)
        runtime = home / "runtime"
        runtime.mkdir()
        self.path = runtime / "pose40.bin"
        self.enterContext(patch.dict(os.environ, {
            "DRGATE_DB": str(runtime / "training_hand23.json"),
            "DRGATE_OSIRIS": "1", "H113_VARIANT": "full", "H113_TALENTS40": "1",
        }))
        # Load only the actual two pure modules from separate temporary copies.
        # The production profile resolver runs on the private synthetic layout.
        self.enterContext(patch.dict(sys.modules))
        for name in ("roster18", "motion40"):
            src = server / (name + ".py")
            src.write_bytes((SERVER / src.name).read_bytes())
            spec = importlib.util.spec_from_file_location(name, src)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        self.visual = sys.modules["motion40"]
        session = SimpleNamespace(
            avatar_id=b"owner", avatar={"roleid": "1"}, space_id="practice",
            guids={b"owner": 1}, position=(1., 3., 4.), yaw=0., slot="energy",
            places={TARGET: (2., 3., 4.), OTHER: (-5., 7., 9.)},
            equipped={"energy": ("test_weapon", "aw05a02")},
            characters=SimpleNamespace(
                looks=lambda: dict(Role_roleID="h113", charid="a113", Reliquary_nowReliquaryID=113),
                relic=lambda: ("test_relic", {"weaponID": "relic113"})),
            create_in_space=Mock(), remove_entity=Mock(), entity_call=Mock(), log=Mock())
        self.actor = SimpleNamespace(
            s=session, scene22=Mock(return_value="one"), active=Mock(return_value=True),
            ready=lambda: True, talent20=lambda rank: rank == 6,
            super_on=Mock(return_value=True), fx=Mock())
        self.motion = self.visual.Motion40(self.actor)

    def start(self, dawn=True):
        self.actor.super_on.return_value = dawn
        self.assertTrue(self.motion.start(T0))
        self.assertTrue(self.motion.skin40)
        self.actor.s.create_in_space.assert_not_called()
        self.assertEqual(self.path.read_bytes(), HEADER.pack(MAGIC, 1842 if dawn else 1845, T0))

    def pulse(self, route, now, point, serial):
        data = self.path.read_bytes()
        self.assertEqual(len(data), 40)
        self.assertEqual(HEADER.unpack_from(data), (MAGIC, route, T0))
        self.assertEqual(TAIL.unpack_from(data, 16), (now, *point, serial))

    def test_clock_keeps_legacy_header_and_pulse_adds_only_24_bytes(self):
        self.start()
        prefix = self.path.read_bytes()
        self.assertEqual(len(prefix), 16)
        self.motion.impact(21., TARGET, 40061)
        self.pulse(1842, 21., (2., 4., 4.), 1)
        self.assertEqual(self.path.read_bytes()[:16], prefix)
        self.assertEqual(self.actor.fx.call_args.args[0], "e113a1_boom2")

    def test_gun_pulse_keeps_original_route_after_owner_leaves_form(self):
        self.start(False)
        self.actor.super_on.return_value = True
        self.motion.impact(20.5, OTHER, 40063)
        self.pulse(1845, 20.5, (-5., 8., 9.), 1)
        self.assertEqual(self.actor.fx.call_args.args[0], "e113a2_jingu")

    def test_primary_contacts_merge_for_32ms_without_losing_per_target_fx(self):
        self.start()
        for t, target in [(21., TARGET), (21., OTHER), (21.031, OTHER)]:
            self.motion.impact(t, target, 40061)
        self.pulse(1842, 21., (2., 4., 4.), 1)
        self.assertEqual(self.actor.fx.call_count, 3)
        self.motion.impact(21.033, OTHER, 40061)
        self.pulse(1842, 21.033, (-5., 8., 9.), 2)

    def test_secondary_or_unknown_receipts_cannot_create_or_replace_a_pulse(self):
        self.motion.impact(19., TARGET, 40061)
        self.assertFalse(self.path.exists())
        self.start()
        for code in (40062, 40064, 40004, 2203, None):
            self.motion.impact(20.1, TARGET, code)
        self.motion.impact(20.2, b"missing", 40061)
        self.assertEqual(self.path.stat().st_size, 16)
        self.actor.fx.assert_not_called()
        self.motion.impact(21., TARGET, 40061)
        self.motion.impact(21.5, OTHER, 40062)
        self.pulse(1842, 21., (2., 4., 4.), 1)

    def test_invalid_coordinates_and_invalid_scene_never_enter_clock(self):
        self.start()
        for bad in ((float("nan"), 1., 0.), (1., float("inf"), 1.), (0., 1., -1.e6),
                    ("x", 0., 0.), (), None):
            with self.subTest(point=bad):
                self.actor.s.places[OTHER] = bad
                self.motion.impact(20.5, OTHER, 40061)
                self.assertEqual(self.path.stat().st_size, 16)
        self.actor.active.return_value = False
        self.motion.impact(21., TARGET, 40061)
        self.actor.active.return_value = True
        self.actor.scene22.return_value = "changed"
        self.motion.impact(22., TARGET, 40061)
        self.assertEqual(self.path.stat().st_size, 16)
        self.assertEqual(self.motion.serial40, 0)
        self.actor.fx.assert_not_called()

    def test_end_exclusive_and_cancel_restores_short_stop_clock(self):
        self.start(False)
        self.motion.impact(23.9, TARGET, 40063)
        self.motion.impact(24., OTHER, 40063)
        self.motion.impact(24.3, OTHER, 40063)
        self.pulse(1845, 23.9, (2., 4., 4.), 1)
        self.motion.cancel()
        self.assertFalse(self.motion.skin40)
        self.motion.cancel()
        self.actor.fx.reset_mock()
        self.motion.impact(23.95, OTHER, 40063)
        self.motion.impact(24.4, OTHER, 40063)
        self.actor.fx.assert_not_called()
        self.assertEqual(self.path.read_bytes(), HEADER.pack(MAGIC, 0, 0.))
        self.actor.s.remove_entity.assert_not_called()

    def test_failed_atomic_publish_does_not_consume_serial_or_block_next_hit(self):
        self.start()
        with patch.object(os, "replace", side_effect=PermissionError("fixture busy")):
            self.motion.impact(21., TARGET, 40061)
        self.assertEqual(self.path.read_bytes(), HEADER.pack(MAGIC, 1842, T0))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(self.motion.serial40, 0)
        self.motion.impact(21.01, OTHER, 40061)
        self.pulse(1842, 21.01, (-5., 8., 9.), 1)

    def test_absent_or_mismatched_profile_does_not_touch_storage(self):
        for db in ("", str(self.path.with_name("unrelated.json"))):
            with self.subTest(database=db), patch.dict(os.environ, {"DRGATE_DB": db}):
                self.assertFalse(self.visual._skin_clock40(1842, T0))
                self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_legacy_environment_uses_entity_fallback_without_clock_writes(self):
        del os.environ["H113_TALENTS40"]
        session = self.actor.s
        session.guids[b"echo"] = 2
        session.create_in_space.return_value = b"echo"
        self.motion.record(17., "State.Handle", 304, {"fireType": 60, "skillID": 2203})
        self.assertTrue(self.motion.start(T0))
        self.assertFalse(self.motion.skin40)
        self.assertTrue(self.motion.sync("echo"))
        self.motion.advance(21.1)
        self.assertEqual(self.motion.sent, 1)
        self.motion.impact(21.2, TARGET, 40061)
        self.motion.advance(24.)
        session.remove_entity.assert_called_once_with(b"echo")
        self.assertEqual(session.guids[b"owner"], 1)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
