"""Run offline checks without a game client, runtime data, private logs or a save."""
import argparse
import itertools
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
for profile in ("h110", "h111", "h113", "h209", "h314", "h315"):
    sys.path.insert(0, str(ROOT / "profiles" / profile / "server"))

import antonio
import crystal
import osiris
import osiris_tips
import prepare
import sima
import sjur
import wolf315


def session(role):
    return NS(avatar_id=b'p', characters=NS(role=role), arrived=True, beginner=False,
              position=(0, 0, 0), combat=NS(dead=False), log=lambda text: None,
              abilities=NS(known={}, form=None, charge=lambda *args: None))


def combat_session(role):
    s = session(role)
    s.combat.numbers = itertools.count(1)
    s.combat.life = s.combat.full = {"shield": 200.}
    s.combat.skilled = lambda place: 1.
    s.abilities.number = lambda name: 0.
    s.monsters = {b"m": 5000.}
    s.places = {b"m": (0., 0., 2.)}

    def damage(target, hit, amount, weak=False, how=None):
        s.monsters[target] -= amount

    s.damage = damage
    return s


class ModuleTests(unittest.TestCase):
    def test_crystal_orbs_and_projection(self):
        s = combat_session("h110")
        s.abilities.own, s.abilities.skills = {crystal.V: 1}, {}
        a = crystal.Crystal(s)
        weapons = NS(table=lambda name: {"bow": {"gunType": 11}})
        with patch.object(crystal.time, "monotonic", return_value=10.), patch.dict(sys.modules, combat=weapons):
            for root in range(1, 5):
                a.event(1, {1: root, 10: crystal.V})
                a.event(5, {1: root, 57: 3})
            self.assertEqual(set(s.abilities.skills), {1, 2, 3})
            self.assertAlmostEqual(a.orbs(10.), 0.)
            self.assertAlmostEqual(a.orbs(24.), 100.)
            # Both the direct hit and the splash reported the same target.
            for effect, spell in ((6, 310), (7, 309)):
                a.event(2, {1: effect, 3: 3, 11: spell})
                a.contact(effect, b"m", {})
            self.assertEqual(s.monsters[b"m"], 5000. - crystal.BITE)
            self.assertTrue(a.has(b"m", crystal.MARK, 10.))
            for _ in range(4):
                a.weapon(b"m", {}, 1., False, "bow")
            self.assertEqual((a.stacks, a.bank), (4, 100.))
            a.weapon(b"m", {}, 1., False, "bow")
            self.assertEqual(a.stacks, 0)
            self.assertEqual(s.monsters[b"m"], 5000. - crystal.BITE - 5. - crystal.BONUS)

    def test_crystal_lures_and_charged_beam(self):
        s = combat_session("h110")
        s.yaw = 0.
        s.abilities.own = {crystal.Q: 1}
        s.abilities.cast = lambda *args: None
        s.abilities.until, s.abilities.leaving = 40., False
        a = crystal.Crystal(s)
        with patch.object(crystal.time, "monotonic", return_value=10.) as clock:
            a.event(1, {1: 1, 10: crystal.Q})
            a.event(23, {203: [[1, 1603]], 205: {17: "baitPosList", 18: [[0., .5, 0.]] * 3}})
            a.event(5, {1: 1, 57: 3})
            self.assertEqual(len(a.traps), 3)
            clock.return_value = 11.
            a.tick(11.)
            self.assertTrue(a.stunned(b"m", 11.))
            a.enter()
            a.event(1, {1: 2, 10: crystal.BEAM})
            clock.return_value = 13.
            a.event(23, {203: [[2, 1538]], 205: {5: {"holdTime": 2.}}})
            a.event(5, {1: 2, 57: 3})
            a.event(2, {1: 3, 3: 2, 11: 314})
            self.assertEqual(s.monsters[b"m"], 5000. - crystal.SHATTER)
            for _ in range(2):
                a.contact(3, b"m", {})
            self.assertEqual(s.monsters[b"m"], 5000. - crystal.SHATTER - 2. * crystal.LASER * 1.25)
            clock.return_value = 21.
            a.tick(21.)
            self.assertFalse(a.stunned(b"m", 21.))
            self.assertFalse(a.traps)

    def test_nourish_boundaries(self):
        a = antonio.Antonio(session("h111"))
        self.assertEqual((a.energy, a.state), (50, antonio.ACTIVE))
        for delta, expected in [(50, antonio.RESTLESS), (50, antonio.OVERLOAD),
                                (-50, antonio.OVERLOAD), (-1, antonio.ACTIVE), (-99, 0)]:
            a.change(delta, "test", 1.)
            self.assertEqual(a.state, expected)
        self.assertFalse(a.allow(antonio.SHAPE))
        a.change(3, "test", 2.)
        self.assertTrue(a.allow(antonio.SHAPE))

    def test_construct_and_recall(self):
        a = antonio.Antonio(session("h111"))
        self.assertFalse(a.allow(antonio.RECALL))
        self.assertEqual(a.button_skill(antonio.CREATE, 7), antonio.CREATE)
        a.construct = object()
        self.assertEqual(a.button_skill(antonio.CREATE, 8), antonio.RECALL)
        a.started[8] = True
        self.assertIsNone(a.button_skill(antonio.CREATE, 8))

    def test_osiris_tips_are_optional_per_session(self):
        s = session("h113")
        s.guids = {s.avatar_id: 1}
        messages = []
        s.entity_call = lambda name, text, eid: messages.append((name, text, eid))
        with patch.dict(osiris.os.environ, {"DRGATE_OSIRIS_TIPS": "off"}):
            quiet = osiris.Osiris(s)
        with patch.dict(osiris.os.environ, {"DRGATE_OSIRIS_TIPS": "zh"}):
            chinese = osiris.Osiris(s)
        with patch.dict(osiris.os.environ, {}, clear=True):
            standard = osiris.Osiris(s)
        for actor in (quiet, chinese, standard):
            actor.tip(actor.text("super"))
        self.assertEqual(messages, [("ShowTips", language["super"], s.avatar_id)
                                    for language in (osiris_tips.ZH, osiris_tips.EN)])
        self.assertIn("Daybreak", standard.text("super"))
        self.assertIn("黎明神剑", chinese.text("super"))

    def test_osiris_prompt_options(self):
        with patch.dict(sys.modules, {"msvcrt": NS()}):
            parse = runpy.run_path(str(ROOT / "profiles" / "h113" / "run.py"))["parse"]
        for flags, expected in (([], "en"), (["--tips", "en"], "en"),
                                (["--tips", "zh"], "zh"), (["--tips", "off"], "off"),
                                (["--quiet-tips"], "off")):
            opts, extra = parse(["--range113", *flags, "--mouse"])
            self.assertEqual(opts.tips, expected)
            self.assertTrue(opts.range113)
            self.assertFalse(opts.graphics113)
            self.assertEqual(extra, ["--mouse"])
        opts, extra = parse(["--graphics113", "--tips", "off", "--mouse"])
        self.assertTrue(opts.graphics113)
        self.assertEqual(opts.tips, "off")
        self.assertEqual(extra, ["--mouse"])

    def test_osiris_catalogue(self):
        from string import Formatter
        def arguments(template):
            return {(field, spec) for _, field, spec, _ in Formatter().parse(template) if field}
        self.assertEqual(osiris_tips.EN.keys(), osiris_tips.ZH.keys())
        for key, template in osiris_tips.EN.items():
            with self.subTest(key=key):
                self.assertEqual(arguments(template), arguments(osiris_tips.ZH[key]))
                line = template.format(wisdom=3, energy=160, stacks=2, amount=5, seconds=4.5,
                                       count=2, health=osiris_tips.EN["full"])
                self.assertTrue(line.isascii())
        self.assertEqual(osiris_tips.EN[1842].format(energy=160, stacks=3),
                         "Homing phoenix   Solar 160/200   Reckoning 3")

    def test_osiris_branches_and_timeout(self):
        a = osiris.Osiris(session("h113"))
        with patch.object(osiris.time, "monotonic", return_value=10.) as clock:
            for opening, pair in ((1841, (1842, 1845)), (1848, (1849, 1851))):
                a.switch(opening)
                self.assertEqual(tuple(a.resolve(k, 1) for k in (1841, 1848)), pair)
            clock.return_value = 21.
            self.assertEqual(a.resolve(1841, 1), 1841)
            self.assertEqual(a.mode, 0)

    def test_osiris_energy_and_super(self):
        a = osiris.Osiris(session("h113"))
        a.change(-1000, "test", 0.)
        self.assertEqual(a.energy, 0)
        a.change(1000, "test", 1.)
        self.assertEqual(a.energy, 200)
        self.assertIsNone(a.resolve(2203, 2))
        a.s.abilities.form = {"skillID": 171}
        self.assertEqual(a.resolve(2203, 3), 2203)
        self.assertIsNone(a.resolve(1841, 4))

    def test_sima_ambush_collects_shards_and_bursts_once(self):
        s = combat_session("h209")
        a = sima.Sima(s)
        a.casts[1] = sima.Cast(sima.Q, start=9., released=10.)
        with patch.object(sima.time, "monotonic", return_value=10.):
            a.event(2, {1: 3, 3: 1, 11: 509})
            a.land(3, [float("nan"), 0., 0.], 10.)
            self.assertIsNone(a.zone)
            a.land(3, s.places[b"m"], 10.)
            for _ in range(3):
                a.drop(b"m", 10., "test")
            a.collect(10.)
            self.assertEqual((a.zone.strength, a.energy), (3, 0))
            a.detonate(10., "button")
            a.detonate(10., "button")
            self.assertAlmostEqual(5000. - s.monsters[b"m"], 413.)
            self.assertEqual((a.energy, a.overshield), (3, 96.))
            self.assertEqual(a.absorb(100., 10.), 4.)
            self.assertEqual(a.cds[sima.Q], 22.)

    def test_sima_super_allows_three_releases_and_late_fragment(self):
        s = combat_session("h209")
        s.abilities.skills = {}
        s.abilities.until, s.abilities.leaving = 25., False
        a = sima.Sima(s)
        with patch.object(sima.time, "monotonic", return_value=10.):
            a.enter()
            for root in range(1, 5):
                a.event(1, {1: root, 10: sima.SHOT})
                a.event(5, {1: root, 57: 3})
            self.assertEqual(a.ammo, 0)
            self.assertEqual(set(s.abilities.skills), {1, 2, 3})
            a.event(2, {1: 7, 3: 3, 11: 893})
            a.contact(7, b"m", {})
            a.exit()
            self.assertEqual(s.monsters[b"m"], 5000.)
            a.event(11, {1: 7})
            a.event(11, {1: 7})
            self.assertEqual(s.monsters[b"m"], 5000. - sima.FRAGMENT)

    def test_sjur_marked_bow_and_armor_priority(self):
        s = session("h314")
        s.monsters = {b"m": 1000.}
        s.combat.numbers = itertools.count(1)
        s.abilities.known = {"SkillLite_skillData": {sjur.V: {"button": 9}, sjur.EXTRA: {"button": 0}}}

        def damage(target, hit, amount, weak=False, how=None):
            s.monsters[target] -= amount

        s.damage = damage
        a = sjur.Sjur(s)
        with patch.object(sjur.time, "monotonic", return_value=10.) as clock:
            a.weapon(b"m", {}, 100., False, "aw11c01")
            self.assertEqual((s.monsters[b"m"], a.reserve), (900., 0))
            a.add(b"m", sjur.MARK, sjur.MARK_TIME)
            a.weapon(b"m", {}, 100., False, "aw11c01")
            self.assertEqual((s.monsters[b"m"], a.reserve), (800. - sjur.MASTERY_BASE, 1))
            buttons = s.abilities.known["SkillLite_skillData"]
            self.assertEqual((buttons[sjur.V]["button"], buttons[sjur.EXTRA]["button"]), (0, 9))
            clock.return_value += sjur.RESERVE_TIME + .1
            a.tick(clock.return_value)
            self.assertEqual((buttons[sjur.V]["button"], buttons[sjur.EXTRA]["button"]), (9, 0))
            self.assertEqual(a.reserve, 0)

    def test_sjur_super_ignores_late_and_duplicate_hits(self):
        s = session("h314")
        s.monsters = {b"m": 5000., b"n": 5000.}
        s.combat.numbers = itertools.count(1)
        s.combat.skilled = lambda place: 1.
        s.abilities.leaving, s.abilities.until = False, 20.
        s.abilities.own = {}
        s.abilities.cast = lambda *args: None

        def damage(target, hit, amount, how=None):
            s.monsters[target] -= amount

        s.damage = damage
        a = sjur.Sjur(s)
        with patch.object(sjur.time, "monotonic", return_value=10.):
            a.enter()
            a.event(1, {1: 10, 10: sjur.SHOT})
            a.event(5, {1: 10, 57: 3})
            a.event(2, {1: 12, 3: 10, 11: 698})
            a.contact(12, b"m", {})
            a.event(2, {1: 14, 3: 12, 11: 700})
            a.contact(14, b"m", {})
            self.assertEqual(s.monsters[b"m"], 5000. - sjur.SHOT_BASE)
            a.exit()
            a.contact(12, b"n", {})
            self.assertEqual(s.monsters[b"n"], 5000.)

    def test_wolf315_enhanced_rush_guard_and_late_contact(self):
        s = combat_session("h315")
        s.abilities.own = {wolf315.Q, wolf315.Z, wolf315.EZ}
        s.abilities.cast = lambda skill, root: None
        a = wolf315.Wolf315(s)
        combat = NS(table=lambda name: {"sidearm": {"gunType": 7}}, SHIELD_RATE=1.)
        with patch.object(wolf315.time, "monotonic", return_value=10.) as clock, patch.dict(sys.modules, combat=combat):
            self.assertFalse(a.allowed(wolf315.EZ, 10.))
            for _ in range(3):
                a.weapon(b"m", {}, 1., False, "sidearm")
            self.assertTrue(a.allowed(wolf315.EZ, 10.))
            a.event(1, {1: 1, 10: wolf315.EZ})
            a.event(23, {203: [[1, 3811]], 205: {17: "centerPosClient_1351_1397", 18: s.places[b"m"]}})
            a.event(5, {1: 1, 57: 3})
            a.event(2, {1: 2, 3: 1, 11: 777})
            self.assertEqual((a.stacks, a.shield), (0, wolf315.SHIELD))
            self.assertEqual(a.absorb(40.), 0.)
            self.assertTrue(a.allowed(wolf315.Q, 10.))
            self.assertFalse(a.allowed(wolf315.Z, 10.))
            clock.return_value = 11.2
            a.tick(11.2)
            self.assertEqual(a.casts[1].count, 6)
            a.contact(2, b"m", {})
            self.assertEqual(s.monsters[b"m"], 5000. - 3. - 6. * wolf315.Z_DMG)
            clock.return_value = 14.
            self.assertEqual(a.absorb(40.), 40.)
            self.assertEqual(a.shield, 0.)

    def test_wolf315_super_chain_counts_each_hit_once(self):
        s = combat_session("h315")
        s.abilities.leaving, s.abilities.until = False, 25.
        s.abilities.cast = lambda skill, root: None
        a = wolf315.Wolf315(s)
        with patch.object(wolf315.time, "monotonic", return_value=10.):
            a.enter()
            a.event(1, {1: 1, 10: wolf315.ATTACK})
            a.event(5, {1: 1, 57: 3})
            for effect, spell in ((2, 795), (3, 796)):
                a.event(2, {1: effect, 3: 1, 11: spell})
                a.contact(effect, b"m", {})
                a.contact(effect, b"m", {})
            self.assertEqual(a.chain, 2)
            a.exit()
            a.event(2, {1: 4, 3: 1, 11: 796})
            a.contact(4, b"m", {})
            self.assertEqual(a.chain, 0)
            self.assertAlmostEqual(s.monsters[b"m"], 5000. - wolf315.CUT - wolf315.SPLIT * 1.1)


class ProfileTests(unittest.TestCase):
    def test_patch_and_roster(self):
        roles = ("h110", "h111", "h113", "h114", "h209", "h212", "h308", "h30801", "h314", "h315", "h999")
        hosts = dict(colossus="h30801", tdb114="h114", horus107="h113", hammer201="h212", axe203="h212",
                     shield207="h212", trick302="h212", gold303="h212")
        rows = {k: {"isFormal": k == "h308"} for k in roles}
        deps = dict(abilities=NS(), combat=NS(table=lambda name: rows), gate=NS(), rewards=NS())
        with tempfile.TemporaryDirectory() as scratch, patch.dict(sys.modules, deps):
            for role in prepare.PROFILES:
                with self.subTest(role=role):
                    dest = Path(scratch) / role
                    prepare.prepare(role, SOURCE, dest)
                    self.assertFalse((dest / "runtime").exists())
                    ns = runpy.run_path(str(dest / "server" / "characters.py"))
                    expected = {"h308", hosts.get(role, role)}
                    if role in ("h111", "h113"):
                        expected.add("h114")
                    self.assertEqual(set(ns["everybody"]()), expected)
                    with self.assertRaises(FileExistsError):
                        prepare.prepare(role, SOURCE, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, help="also check patches against the pinned upstream server/")
    SOURCE = parser.parse_args().server
    if not SOURCE:
        ProfileTests = unittest.skip("supply --server for the patch and roster checks")(ProfileTests)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
