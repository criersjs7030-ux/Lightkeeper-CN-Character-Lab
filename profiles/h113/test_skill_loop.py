"""Offline integration checks for the h113 CN profile.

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
from unittest.mock import patch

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
import phoenix_radius
import prologue

GUN = 'aw03c01'
HP = 100_000.
BRANCHES = {1841: (1842, 1845), 1848: (1849, 1851)}
NORMAL = (1841, 1848)
SLOTS = {50: 1848, 51: 1841, 52: 1842, 53: 1845, 54: 1849,
         55: 1851, 90: 813, 95: 824, 3: 171}
SUPER = {60: 2203, 56: 2204, 57: 2207, 58: 2208}
SYNC, DETAIL = 'BuffLite_syncBuffData', 'BuffLite_detailBuffData'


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

    def buff_writes(self, owner):
        return [(args[1], args[2]) for args, _ in self.calls
                if len(args) == 3 and args[0] == owner and isinstance(args[1], list)
                and len(args[1]) == 2 and args[1][0] in (SYNC, DETAIL)]

    def buffs(self, owner, buff):
        return [path[1] for path, data in self.buff_writes(owner)
                if path[0] == SYNC and data and data['buffID'] == buff]

    def updates(self, *path):
        return [args[2] for args, _ in self.calls
                if len(args) == 3 and args[0] == self.avatar_id and args[1] == list(path)]


class TestOsiris(unittest.TestCase):
    def setUp(self):
        self.now = 1000.
        clock = patch('time.monotonic', side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.s = Arena()
        self.a = self.s.abilities.osiris
        self.s.abilities.tick(self.now)

    def advance(self, seconds):
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, round(self.now + .1, 6))
            self.s.abilities.tick(self.now)

    def buttons(self):
        data = self.s.abilities.known['SkillLite_skillData']
        visible = [k for k in SLOTS.values() if data[k]['button'] in (9, 10)]
        self.assertEqual(len(visible), 2)
        return tuple(next(k for k in visible if data[k]['button'] == b) for b in (10, 9))

    def combo(self, opener, branch):
        self.assertEqual(self.buttons(), NORMAL)
        self.s.activate(opener)
        self.assertEqual(self.a.mode, opener)
        self.assertEqual(self.buttons(), BRANCHES[opener])
        self.advance(.3)
        root = self.s.activate(branch)
        self.assertEqual(self.a.mode, 0)
        self.assertEqual(self.buttons(), NORMAL)
        return root

    def assert_native(self, owner, buff, duration, **custom):
        writes = self.s.buff_writes(owner)
        ids = self.s.buffs(owner, buff)
        self.assertTrue(ids, f'No native buff {buff} sent to {owner!r}')
        cid = ids[-1]
        events = [(path, data) for path, data in writes if path[1] == cid]
        self.assertEqual([path for path, _ in events], [[SYNC, cid], [DETAIL, cid]])
        sync, detail = (data for _, data in events)
        self.assertEqual((sync['cid'], sync['casterID']), (cid, 'p'))
        self.assertEqual((detail['cid'], detail['targetID']), (cid, owner.decode()))
        self.assertEqual(detail['duration'], duration)
        self.assertEqual(detail['endTime'], detail['startTime'] + duration if duration > 0 else -1.)
        if custom:
            self.assertEqual(detail['customArgs'], custom)
        return cid

    def assert_removed(self, owner, cid):
        # CancelBuff runs on sync removal and still needs the old detail.
        writes = self.s.buff_writes(owner)
        self.assertEqual([path for path, data in writes if path[1] == cid and data is None],
                         [[SYNC, cid], [DETAIL, cid]])

    def flare(self, *, flight=False):
        root = self.combo(1841, 1845)
        seek = self.s.spell(root, 985)
        path = {106: [0, 1, 0], 107: [0, 0, 1], 4: {7: [0, 1, 2]}}
        return self.s.spell(seek, 1018, path if flight else None)

    def test_profile_and_registered_slots(self):
        self.assertEqual(Path(gate.TABLES).resolve(), (PROFILE / 'runtime/tables').resolve())
        self.assertEqual(combat.table('RoleData')['h113']['reliquary'], 113)
        self.assertEqual(combat.table('ReliquaryData')['113']['weaponID'], 'relic113')
        slots = self.s.loadout['Slot_slotData']
        self.assertEqual({k: slots[k]['skillID'] for k in SLOTS}, SLOTS)
        self.assertEqual(self.buttons(), NORMAL)
        self.assertEqual((slots[90]['maxEnergy'], slots[90]['curEnergy'], self.a.energy),
                         (200, 200, 200))

    def test_all_four_combinations_cost_once_and_restore_both_buttons(self):
        for opener, choices in BRANCHES.items():
            for branch in choices:
                with self.subTest(branch=branch):
                    self.s = Arena()
                    self.a = self.s.abilities.osiris
                    root = self.combo(opener, branch)
                    self.assertEqual(self.a.energy, 160)
                    self.assertEqual(self.a.stacks, 3)
                    self.s.send((5, {1: root, 57: 3}))
                    self.s.activate(branch, root=root)
                    self.assertEqual((self.a.energy, self.a.stacks), (160., 3))
                    self.assertEqual(self.buttons(), NORMAL)

    def test_repeated_opener_does_not_choose_a_branch(self):
        root = self.s.activate(1841)
        self.s.activate(1841, root=root)
        self.assertEqual(self.buttons(), BRANCHES[1841])
        self.assertEqual((self.a.energy, self.a.stacks), (200, 0))

    def test_stale_client_button_maps_to_selected_branch(self):
        self.s.activate(1848)
        self.advance(.4)
        # The V opener has already replaced Q when the client sends old Q.
        self.s.activate(1841)
        self.assertEqual(self.buttons(), NORMAL)
        self.assertEqual(self.s.combat.life['hp'], 135.)
        self.assertEqual((self.a.energy, self.a.stacks), (160, 3))

    def test_missing_release_can_be_resolved_by_the_branch_spell(self):
        # CN verification at 18:24:09: the first 1851 issued 512 without
        # phase 3. Reproduce that event order with anonymous target data.
        self.s.activate(1848, root=33)
        self.s.send((1, {1: 35, 10: 1851}), (5, {1: 35, 57: 1}))
        self.assertEqual(self.buttons(), BRANCHES[1848])
        self.s.spell(35, 512)
        self.assertEqual(self.buttons(), NORMAL)
        self.s.send((5, {1: 35, 57: 3}))
        self.assertEqual((self.a.energy, self.a.stacks), (160, 3))
        self.advance(.6)
        self.assertEqual(self.s.monsters[b'm'], HP - 55.)

    def test_burst_distinguishes_misses_and_multiple_bullets_from_one_press(self):
        # In the CN profile one trigger pull (63) produced four 1201
        # projectiles. Only the middle pair reported a hit.
        self.combo(1848, 1849)
        self.s.send((1, {1: 63}), (5, {1: 63, 57: 1}))
        for index, cid in enumerate((65, 67, 69, 71), start=12):
            self.s.send((5, {1: 63, 210: index, 57: 3}), (2, {1: cid, 3: 63, 14: 1201}))
            if cid in (67, 69):
                self.s.hit(cid)
        self.assertEqual((self.a.energy, self.a.stacks), (168, 1))
        self.assertEqual(self.s.monsters[b'm'], HP - 2 * (1 + 44))

    def test_unselected_branch_and_foreign_events_do_not_spend_or_hit(self):
        self.s.activate(1842)
        self.s.activate(1848, owner='stranger')
        self.s.activate(1841)
        self.s.activate(1851)
        self.s.hit(9000, owner='stranger')
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertEqual((self.a.energy, self.a.stacks), (200, 0))
        self.assertEqual(self.buttons(), BRANCHES[1841])

    def test_hold_keeps_selected_branch_then_timeout_cancels(self):
        self.s.activate(1848)
        self.s.abilities.hold(GUN)
        self.assertEqual(self.buttons(), BRANCHES[1848])
        self.advance(10.5)
        self.assertEqual(self.buttons(), NORMAL)
        self.assertEqual((self.a.mode, self.a.energy, self.a.stacks), (0, 200, 0))

    def test_energy_recovers_and_clamps_in_slot_90(self):
        self.combo(1841, 1845)
        self.assertIn(160, self.s.updates('Slot_slotData', 90, 'curEnergy'))
        self.advance(1.2)
        self.assertEqual(self.a.energy, 165)
        self.advance(12.)
        self.assertEqual(self.a.energy, 200)
        self.assertEqual(self.s.updates('Slot_slotData', 90, 'curEnergy')[-1], 200)

    def test_passive_context_once_per_life_and_hold_preserves_energy(self):
        self.advance(1.6)
        cid = self.a.passive_cid
        self.assertGreater(cid, 0)
        self.combo(1848, 1849)
        self.s.abilities.hold(GUN)
        data = self.s.abilities.known
        self.assertEqual(data['SkillLite_skillData'][813]['cid'], cid)
        self.assertEqual(data['Slot_slotData'][90]['curEnergy'], 160)
        self.assertEqual(data['Slot_slotData'][95]['curEnergy'], 30)
        self.s.combat.dead = True
        self.advance(.2)
        self.s.combat.dead = False
        self.advance(2.)
        self.assertGreater(self.a.passive_cid, cid)
        self.assertEqual(self.s.updates('SkillLite_skillData', 813, 'cid'),
                         [cid, 0, self.a.passive_cid])
        self.assertEqual(self.s.updates('Slot_slotData', 95, 'curEnergy')[-1], 0)

    def test_solar_gate_and_empty_slot(self):
        self.a.change(-161., 'fixture', self.now)
        self.s.activate(1841)
        self.assertEqual(self.buttons(), NORMAL)
        self.assertEqual(self.a.energy, 39.)
        self.a.change(1., 'fixture', self.now)
        self.combo(1848, 1849)
        self.assertEqual(self.a.energy, 0.)
        self.s.fire()
        self.assertEqual((self.a.energy, self.a.stacks), (4., 2))

    def test_hit_on_immune_target_does_not_proc_mastery(self):
        self.combo(1848, 1849)
        self.s.npcs[b'm'].immune = True
        self.s.fire()
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.assertEqual((self.a.energy, self.a.stacks), (160, 3))

    def test_reckoning_capped_at_ten_stacks(self):
        for _ in range(4):
            self.combo(1848, 1849)
            self.advance(1.1)
        self.assertEqual(self.a.stacks, 10)
        self.assertEqual(self.s.updates('Slot_slotData', 95, 'curEnergy')[-1], 100)

    def test_localized_phoenix_prompts_leave_damage_numbers_intact(self):
        for language, expected in (("en", "Homing phoenix"), ("zh", "追踪"), ("off", None)):
            with self.subTest(language=language), patch.dict(os.environ, DRGATE_OSIRIS_TIPS=language):
                arena = Arena()
                arena.abilities.tick(self.now)
                arena.activate(1841)
                root = arena.activate(1842)
                arena.hit(arena.spell(arena.spell(root, 984), 982))
                lines = [args[1] for args, _ in arena.calls if args and args[0] == "ShowTips"]
                if expected:
                    self.assertTrue(any(expected in line for line in lines), lines)
                    if language == "en":
                        self.assertTrue(all(line.isascii() for line in lines))
                else:
                    self.assertEqual(lines, [])
                self.assertEqual(arena.hints(), [(65, False)])
                self.assertEqual(arena.monsters[b'm'], HP - 65)

    def test_branch_firebird_prefers_a_reported_target_and_ignores_replay(self):
        root = self.combo(1841, 1842)
        seek = self.s.spell(root, 984)
        self.s.hit(seek, b'n')
        self.assertEqual(self.s.monsters[b'n'], HP)
        bullet = self.s.spell(seek, 982)
        self.s.hit(bullet, b'n')
        self.assertEqual(self.s.monsters[b'n'], HP - 65)
        self.s.hit(bullet, b'n')
        self.advance(1.2)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP - 65})
        self.s.hit(bullet, b'n')
        self.assertEqual(self.s.monsters[b'n'], HP - 130)

    def firebird(self):
        root = self.combo(1841, 1842)
        return root, self.s.spell(self.s.spell(root, 984), 982)

    def test_firebird_gates_each_victim_and_cast_independently(self):
        _, first = self.firebird()
        self.s.hit(first, b'm')
        self.s.hit(first, b'n')
        self.advance(.19)
        self.s.hit(first, b'n')
        self.assertEqual(self.s.monsters, {b'm': HP-65, b'n': HP-65})
        self.advance(.01)
        self.s.hit(first, b'n')
        self.assertEqual(self.s.monsters[b'n'], HP-130)
        _, second = self.firebird()
        self.s.hit(first)
        self.s.hit(second)
        self.assertEqual(self.s.monsters[b'm'], HP-195)

    def test_firebird_flight_and_immune_hits_do_not_start_damage(self):
        root, cid = self.firebird()
        self.advance(3.)
        self.s.npcs[b'm'].immune = True
        self.s.hit(cid)
        self.s.npcs[b'm'].immune = False
        self.s.hit(cid, owner='z')
        self.assertEqual(self.s.monsters[b'm'], HP)
        self.assertIsNone(self.a._phoenix[root].limit)
        self.s.hit(cid)
        self.advance(4.)
        self.s.hit(cid)
        self.assertEqual(self.s.monsters[b'm'], HP-130)

    def test_firebird_rejects_second_projectile_and_end_replay(self):
        root, cid = self.firebird()
        duplicate = self.s.spell(cid, 982)
        self.s.hit(duplicate)
        self.s.send((11, {1: duplicate}))
        self.s.hit(cid)
        self.s.send((11, {1: cid}))
        self.assertNotIn(root, self.a._phoenix)
        self.advance(.3)
        self.s.hit(cid)
        self.assertEqual(self.s.monsters[b'm'], HP-65)

    def test_firebird_miss_never_falls_back_to_nearby_enemy(self):
        root, cid = self.firebird()
        self.advance(5.1)
        self.s.hit(cid)
        self.assertNotIn(root, self.a._phoenix)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})

    def test_full_overlapping_contacts_at_max_rank(self):
        self.s.relics = NS(levels={'h113': {'21': 18}})
        _, cid = self.firebird()
        start = self.now
        for i in range(121):
            self.now = start + i / 20
            self.s.hit(cid)
        self.assertEqual(self.s.hints(), [(260, False)] * 25)
        self.assertEqual(self.s.monsters[b'm'], HP-25*260)

    def test_firebird_kill_extends_by_one_second_up_to_ten(self):
        root, cid = self.firebird()
        start = self.now
        def kill(target, *args):
            self.s.monsters[target] = 0.
            return True
        with patch.object(self.a, 'damage', side_effect=kill):
            for i in range(7):
                self.s.monsters[b'm'] = 1.
                self.s.hit(cid)
                self.assertAlmostEqual(self.a._phoenix[root].expiry, start + min(6+i, 10))
                self.advance(.3)

    def test_summon_source_is_owner_scoped_and_bonus_is_optional(self):
        self.s.relics = NS(levels={'h104': {21: 18}, 'h113': {21: 0}})
        root, cid = self.firebird()
        calls = []
        def bonus(source, target):
            calls.append((source, target))
            return .25
        self.s.osiris_summon_bonus = bonus
        self.s.hit(cid)
        self.assertEqual(calls, [(phoenix_radius.Source(b'p', 'h113', root, cid, 1842, (21,)), b'm')])
        self.assertEqual(self.s.monsters[b'm'], HP - 65 * 1.25)
        self.s.fire()
        self.assertEqual(len(calls), 1)
        self.advance(.3)
        self.s.avatar_id = b'new'
        self.a.hit(cid, b'm', {})
        self.assertEqual(len(calls), 1)

    def practice_pass(self, cid, *, practice=True, z=-.1, heading=1.):
        self.s.enemies.practice113 = practice
        npc = self.s.npcs[b'm']
        npc.prefab_id, npc.speed, npc.way = phoenix_radius.CAPTAIN, 0., []
        info = {7: [0., 1., z], 8: [0., 1., 1.4], 42: [0., 0., heading]}
        report = {1: cid, 4: info, 16: [{21:'m', 27:info[8]}]}
        with patch('phoenix_radius.asyncio.get_running_loop') as loop:
            self.s.send((3, report))
            return loop.return_value.call_later

    def test_one_outer_shell_hit_only_for_inward_static_practice_contact(self):
        _, cid = self.firebird()
        timer = self.practice_pass(cid)
        timer.assert_called_once()
        delay, callback, *args = timer.call_args.args
        self.assertEqual(delay, .2)
        self.advance(delay)
        callback(*args)
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP-130, b'n': HP})

    def test_outer_shell_ignores_field_exit_and_out_of_range(self):
        _, cid = self.firebird()
        for kwargs in ({'practice': False}, {'heading': -1.}, {'z': .9}):
            self.practice_pass(cid, **kwargs).assert_not_called()
            self.advance(.3)
        self.assertEqual(self.s.monsters[b'm'], HP-195)

    def test_projection_cancelled_by_new_report_movement_end_or_reset(self):
        for reason in ('newer', 'moved', 'end', 'reset', 'immune'):
            with self.subTest(reason=reason):
                self.s = Arena()
                self.a = self.s.abilities.osiris
                _, cid = self.firebird()
                timer = self.practice_pass(cid)
                delay, callback, *args = timer.call_args.args
                if reason == 'newer':
                    self.s.hit(cid)
                elif reason == 'moved':
                    self.s.places[b'm'][0] += 1.
                elif reason == 'end':
                    self.s.send((11, {1:cid}))
                elif reason == 'reset':
                    self.a.reset()
                else:
                    self.s.npcs[b'm'].immune = True
                self.advance(delay)
                callback(*args)
                self.assertEqual(self.s.monsters[b'm'], HP-65)

    def test_repeated_firebird_contact_after_expiry_does_not_restart_damage(self):
        root = self.combo(1841, 1842)
        bullet = self.s.spell(self.s.spell(root, 984), 982)
        self.s.hit(bullet)
        self.advance(6.)
        hp = self.s.monsters.copy()
        for _ in range(8):
            self.s.hit(bullet)
            self.advance(.3)
        self.assertEqual(self.s.monsters, hp)

    def test_flare_flight_defers_early_hit_and_resolves_once(self):
        shot = self.flare(flight=True)
        # First contact wins over the preview, replay and fallback cone.
        self.s.hit(shot, b'n')
        self.s.hit(shot, b'm')
        self.advance(.3)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertFalse(self.s.buffs(b'n', 2711))
        self.advance(.1)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP - 75})
        cid = self.assert_native(b'n', 2711, 6., weakCnt=6)
        self.s.hit(shot, b'n')
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP - 75})
        self.assertEqual(self.s.buffs(b'n', 2711), [cid])
        self.assertFalse(self.s.buffs(b'm', 2711))

    def test_death_clears_flare_in_flight_before_early_hit_can_land(self):
        shot = self.flare(flight=True)
        self.s.hit(shot)
        self.advance(.1)
        self.s.combat.dead = True
        self.advance(.1)
        self.assertFalse(self.a._paths)
        self.assertFalse(self.a._arrivals)
        self.assertFalse(self.a._pending)
        self.s.combat.dead = False
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertFalse(self.s.buffs(b'm', 2711))

    def test_flare_recast_replaces_native_weak_point_on_same_target(self):
        self.s.hit(self.flare())
        first = self.assert_native(b'm', 2711, 6., weakCnt=6)
        self.advance(1.)
        self.s.hit(self.flare())
        second = self.assert_native(b'm', 2711, 6., weakCnt=6)
        self.assertNotEqual(first, second)
        self.assertEqual(self.s.buffs(b'm', 2711), [first, second])
        self.assert_removed(b'm', first)
        writes = self.s.buff_writes(b'm')
        second_start = next(i for i, (path, _) in enumerate(writes) if path == [SYNC, second])
        self.assertIn(([DETAIL, first], None), writes[:second_start])
        self.advance(5.)
        self.assertNotIn(([SYNC, second], None), self.s.buff_writes(b'm'))
        self.advance(1.2)
        self.assert_removed(b'm', second)

    def test_body_hit_on_marked_target_does_not_trigger_weak_point(self):
        self.s.hit(self.flare())
        self.s.fire(part='body')
        self.assertEqual(self.s.monsters[b'm'], HP - 75 - 1 - 44)
        self.assertEqual(self.s.hints()[-2:], [(1., False), (44., False)])
        self.assertEqual((self.a.energy, self.a.stacks), (164, 2))
        # A body hit must not put the actual weak point on cooldown.
        self.s.fire(part='Buff2711')
        self.assertEqual(self.s.hints()[-3:], [(1.02, True), (30., True), (44., False)])

    def test_weak_point_and_mastery_consume_only_once_per_projectile(self):
        shot = self.flare()
        self.s.hit(shot)
        cid = self.assert_native(b'm', 2711, 6., weakCnt=6)
        self.assertEqual(self.s.monsters[b'm'], HP - 75)
        gun = self.s.fire(part='Buff2711')
        self.assertEqual(self.a.stacks, 2)
        self.assertEqual(self.s.hints()[-3:], [(1.02, True), (30., True), (44., False)])
        self.assertAlmostEqual(self.s.monsters[b'm'], HP - 75 - 1.02 - 30 - 44)
        self.assertEqual(self.a.energy, 168)
        self.s.hit(gun, part='Buff2711')
        self.assertEqual((self.a.energy, self.a.stacks), (168, 2))
        self.assertAlmostEqual(self.s.monsters[b'm'], HP - 75 - 1.02 - 30 - 44)
        self.advance(6.5)
        self.assert_removed(b'm', cid)
        self.s.fire(part='Buff2711')
        self.assertEqual(self.s.hints()[-2:], [(1., False), (44., False)])

    def test_support_native_buff_targets_self_and_expires(self):
        self.combo(1848, 1849)
        cid = self.assert_native(self.s.avatar_id, 2703, 7.)
        self.advance(6.9)
        self.assertNotIn(([SYNC, cid], None), self.s.buff_writes(self.s.avatar_id))
        self.advance(.2)
        self.assert_removed(self.s.avatar_id, cid)

    def test_support_heals_an_injured_avatar_and_respects_max_hp(self):
        self.combo(1848, 1849)
        self.assertEqual(self.s.combat.life, dict(hp=135., shield=0.))
        self.advance(1.2)
        self.assertEqual(self.s.combat.life['hp'], 155.)
        self.s.combat.life['hp'] = 499.
        self.advance(1.2)
        self.assertEqual(self.s.combat.life['hp'], 500.)

    def test_precision_support_uses_hit_part_and_has_its_own_cooldown(self):
        self.combo(1848, 1849)
        spots = {'upper': dict(isWeak=True, activeBoneList=['head'])}
        with patch.object(combat, 'weak_spots', return_value=spots):
            self.s.fire(weak=True)
            self.assertEqual(self.s.combat.life['hp'], 160.)
            self.s.fire(weak=True)
            self.assertEqual(self.s.combat.life['hp'], 160.)
            self.advance(.4)
            self.s.fire(weak=True)
            self.assertEqual(self.s.combat.life['hp'], 185.)

    def test_precision_during_support_reaches_cap_then_expires(self):
        self.combo(1848, 1849)
        start = self.now
        self.s.combat.life['hp'] = self.s.combat.full['hp']
        with patch.object(combat, 'weak_spots', return_value={'head': dict(isWeak=True)}):
            for i in range(6):
                self.s.fire(weak=True)
                self.advance(.5)
        self.assertAlmostEqual(self.a._support_until, start + 15.)
        self.assertEqual(self.s.combat.life['hp'], 500.)
        self.advance(12.1)
        self.assertEqual(self.a._support_until, 0.)
        self.assertNotIn((self.s.avatar_id, 2703), self.a._native)

    def test_ward_tracks_without_shots_and_skips_stale_hits(self):
        root = self.combo(1848, 1851)
        self.advance(.4)
        self.assertEqual(self.a._locked, b'm')
        self.assertEqual(self.s.monsters[b'm'], HP)
        bullet = self.s.spell(root, 512)
        self.s.hit(bullet)
        self.s.hit(bullet)
        self.advance(3.)
        self.assertEqual(self.s.monsters[b'm'], HP - 3*55.)
        self.assertEqual(self.a._ward_left, 0)
        self.assertIsNone(self.a._field)

    def test_traits_are_loaded_preserved_and_timeout(self):
        self.advance(1.7)
        cid = [self.s.abilities.known['SkillLite_skillData'][k]['cid'] for k in (912,902,904,824)]
        self.assertEqual(len(set(cid)), 4)
        self.assertTrue(all(cid))
        self.s.activate(1841)
        self.assertEqual(self.a.guard_factor(), .9)
        self.assertEqual(self.a.precision_factor(), 1.02)
        self.s.abilities.hold(GUN)
        self.assertEqual([self.s.abilities.known['SkillLite_skillData'][k]['cid']
                          for k in (912,902,904,824)], cid)
        self.advance(2.1)
        self.assertEqual(self.a.guard_factor(), 1.)
        self.advance(8.)
        self.assertEqual(self.a.precision_factor(), 1.)

    def test_near_defence_does_not_hit_an_enemy_outside_five_metres(self):
        self.s.places[b'n'][:] = [0., 0., 6.]
        self.combo(1848, 1851)
        self.advance(.8)
        self.assertLess(self.a.move_factor(b'm'), 1.)
        self.assertLess(self.s.monsters[b'm'], HP)
        self.advance(8.)
        self.assertEqual(self.a.move_factor(b'm'), 1.)
        self.assertEqual(self.s.monsters[b'n'], HP)

    def test_guard_reduces_actual_shield_loss_then_expires(self):
        self.s.combat.life['shield'] = 200.
        self.combo(1848, 1851)
        self.s.combat.wound(None, 40., None)
        self.assertEqual(self.s.combat.life['shield'], 170.)
        self.advance(7.2)
        self.s.combat.wound(None, 40., None)
        self.assertEqual(self.s.combat.life['shield'], 130.)

    def test_no_nearby_enemy_means_no_fallback_damage(self):
        self.s.places[b'm'][:] = [0., 0., 120.]
        self.s.places[b'n'][:] = [0., 0., 125.]
        self.combo(1841, 1842)
        self.advance(8.)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})

    def test_super_native_float_buff_cleared_on_leave_and_timeout(self):
        self.s.activate(171)
        cid = self.assert_native(self.s.avatar_id, 3125, -1.)
        self.s.abilities.leave()
        self.assert_removed(self.s.avatar_id, cid)
        self.s.activate(171)
        again = self.assert_native(self.s.avatar_id, 3125, -1.)
        self.assertNotEqual(cid, again)
        self.advance(34.)
        self.assert_removed(self.s.avatar_id, again)

    def test_super_equips_all_replacements_and_restores_normal_buttons(self):
        self.s.activate(1841)
        self.s.activate(171)
        self.assertTrue(self.a.super_on())
        self.assertEqual(self.s.abilities.form['TransformID'], 100)
        for slot, skill in SUPER.items():
            self.assertEqual(self.s.updates('Slot_slotData', slot)[-1]['skillID'], skill)
        self.s.activate(1848)
        self.assertEqual(self.a.mode, 0)
        self.s.abilities.leave()
        self.assertFalse(self.a.super_on())
        for slot in SUPER:
            self.assertIsNone(self.s.updates('Slot_slotData', slot)[-1])
        self.assertEqual(self.buttons(), NORMAL)

    def test_super_sword_third_attack_splash(self):
        self.s.activate(171)
        for expected in (100., 100., 160.):
            before = self.s.monsters.copy()
            self.s.activate(2203)
            self.advance(.9)
            for target in before:
                self.assertEqual(before[target] - self.s.monsters[target], expected)

    def test_native_phoenix_sword_wins_over_fallback_and_deduplicates_splash(self):
        self.s.activate(171)
        root = self.s.activate(2203)
        seek = self.s.spell(root, 1182)
        self.s.hit(seek)
        self.assertEqual(self.s.monsters[b'm'], HP)
        blade = self.s.spell(seek, 1181)
        self.s.hit(blade)
        self.assertEqual(self.s.monsters[b'm'], HP - 160.)
        splash = self.s.spell(blade, 1180)
        self.s.hit(splash)
        self.s.hit(splash, b'n')
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP - 160., b'n': HP - 160.})

    def test_leaving_super_cancels_delayed_dive_and_sword(self):
        self.s.activate(171)
        self.s.activate(2203)
        self.s.activate(2207)
        self.s.abilities.leave()
        self.advance(1.)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertEqual(self.s.combat.life['hp'], 100.)

    def test_super_timeout_restores_both_buttons(self):
        self.s.activate(171)
        self.advance(34.)
        self.assertFalse(self.a.super_on())
        self.combo(1841, 1845)

    def test_dive_heals_and_respects_area(self):
        self.s.places[b'n'][:] = [0., 0., 10.]
        self.s.activate(171)
        self.s.activate(2207)
        self.advance(.8)
        self.assertEqual(self.s.monsters, {b'm': HP - 110., b'n': HP})
        self.assertGreater(self.s.combat.life['hp'], 100.)

    def test_super_attacks_require_transform(self):
        for skill in SUPER.values():
            self.s.activate(skill)
        self.advance(1.2)
        self.assertEqual(self.s.monsters, {b'm': HP, b'n': HP})
        self.assertEqual(self.s.combat.life['hp'], 100.)

    def test_death_scene_or_role_change_clears_in_flight_attacks(self):
        for reason in ('death', 'scene', 'role'):
            with self.subTest(reason=reason):
                self.s = Arena()
                self.a = self.s.abilities.osiris
                self.combo(1841, 1842)
                if reason == 'death':
                    self.s.combat.dead = True
                elif reason == 'role':
                    self.s.characters.role = 'h114'
                else:
                    self.s.begin_mission(None)
                self.advance(2.)
                self.assertEqual((self.a.mode, self.a.energy, self.a.stacks), (0, 200, 0))
                self.assertEqual(self.s.monsters.get(b'm', HP), HP)

    def test_other_role_can_still_fire_weapon_without_osiris_bonus(self):
        self.s.characters.role = 'h114'
        self.s.fire()
        self.assertEqual(self.s.monsters[b'm'], HP - 1.)
        self.assertEqual(self.a.stacks, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
