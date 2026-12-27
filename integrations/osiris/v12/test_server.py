"""Test V12 against a prepared server and CN tables, without a client or a player save.

Run with Python 3.14 in isolated mode. Only Python sources from server9 are copied
into a temporary profile. No files from the profile's runtime or restore are used.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


TAN, OSIRIS, THIRD = "h104", "h113", "h303"
STAR = "Role.SetStarRole"
SWITCH = "Role.SwitchRole"
GROW = "Reliquary.TrySkillLevelUp"
PUT = "Backpack.PutOn"
ART = "Artifact.PutOnArtifactFragment"
PLAYER = b"player"


def fixture():
    """A disposable practice character with separate relics and spare equipment."""
    gun = rewards.new_weapon(30003205, 1)
    piece = rewards.new_artifact(7306023, 1)
    gun.update(uid="spare", isNew=False)
    piece.update(uid="piece", isNew=False)
    return {
        "name": "Practice", "roleid": "1", "role": TAN, "teamLevel": 120,
        "tanInventoryV1": True, "stars": [TAN], "items": {"2000001": 2000000, "4200001": 99},
        "weapons": {"spare": gun}, "artifacts": {"piece": piece},
        "roles": {
            TAN: {"primeLevel": 1, "reliquaryData": {"levelData": {"21": 1}}},
            OSIRIS: {"primeLevel": 2, "reliquaryData": {"levelData": {"21": 3}}},
        },
    }


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.clock = Mock()
        self.clock.monotonic.return_value = 1000.
        self.enterContext(patch.object(panel10, "time", self.clock))
        gate.DB.data = {"avatars": {"1": fixture()}}
        self.login()

    def login(self):
        # Keep the real login, skill, equipment, transaction and save handlers.
        # Capture the resulting client properties instead of sending any traffic.
        self.s = s = gate.GateSession(None, None, bytes(6))
        s.log, s.call, s.set_props = Mock(), Mock(), Mock()
        s.list_append, s.list_pop = Mock(), Mock()
        self.replies, self.properties = [], []

        def reply(name, *args, eid=None):
            self.replies.append((name, *growth.client_args(s, name, args)))

        def write(eid, path, value, *args, **kwargs):
            self.properties.append((list(growth.view_path(s, path)), deepcopy(value)))

        s.entity_call, s.set_attr = reply, write
        s.area_create = Mock(return_value=PLAYER)
        s.avatar_login(1)
        s.settled = True
        self.display = s.area_create.call_args.args[1]

    def send(self, name, *args, eid=PLAYER):
        self.s.on_game_entity_method({
            1: [eid], 3: [gate.pb_field(1, name.encode())], 11: [gate.mpack.pack(list(args))]})

    def toggle(self):
        self.send(STAR, TAN, False)
        self.clock.monotonic.return_value += 2.1

    def check_owner(self, role):
        self.assertEqual(self.s.characters.role, role)
        self.assertEqual(self.s.avatar["role"], role)
        self.assertEqual((runtime / "portrait.owner").read_bytes() == b"h113", role == OSIRIS)
        self.assertEqual(1841 in self.s.abilities.own, role == OSIRIS)
        active = {slot: uid for slot, (uid, _) in self.s.equipped.items()}
        self.assertEqual(active, self.s.characters.equips[role])
        self.assertTrue(set(self.s.characters.equips[TAN].values()).isdisjoint(
            self.s.characters.equips[OSIRIS].values()))

    def test_star_and_round_trip(self):
        self.check_owner(TAN)
        self.assertNotIn("Role_tempRole", self.display)
        cards = self.display["Role_roleData"]
        self.assertIn(TAN, cards)
        self.assertNotIn(OSIRIS, cards)
        self.assertNotIn("t104", cards)
        before = deepcopy(self.s.characters.equips)
        for role, prime, q in ((OSIRIS, 2, 3), (TAN, 1, 1)):
            self.properties.clear()
            self.toggle()
            self.check_owner(role)
            path = ["Role_roleData", TAN]
            self.assertIn((path + ["primeLevel"], prime), self.properties)
            self.assertIn((path + ["reliquaryData", "reliquaryID"], int(role[1:])), self.properties)
            self.assertIn((path + ["equips"], before[role]), self.properties)
            self.assertEqual(self.s.relics.levels[role][21], q)
            self.assertEqual(self.s.characters.equips, before)
            self.assertEqual(self.s.avatar["stars"], [TAN])

    def test_third_character_and_favorites(self):
        self.toggle()
        self.send(SWITCH, THIRD)
        self.check_owner(THIRD)
        self.send(STAR, THIRD, True)
        self.assertEqual(self.s.avatar["stars"], [TAN, THIRD])
        self.send(STAR, THIRD, False)
        self.assertEqual(self.s.avatar["stars"], [TAN])
        self.send(SWITCH, OSIRIS)
        self.check_owner(THIRD)
        self.clock.monotonic.return_value += 2.1
        self.toggle()
        self.check_owner(OSIRIS)
        self.send(SWITCH, THIRD)
        self.send(SWITCH, TAN)
        self.check_owner(TAN)

    def test_switch_guard(self):
        self.s.settled = False
        self.send(STAR, TAN, False)
        self.check_owner(TAN)
        self.s.settled = True
        self.send(STAR, TAN, False)
        self.check_owner(OSIRIS)
        before = deepcopy(self.s.avatar)
        self.send(STAR, TAN, False)
        self.send(GROW, TAN, "1814", 4)
        self.send(PUT, "spare", TAN)
        self.send(ART, TAN, 3, "piece")
        self.check_owner(OSIRIS)
        self.assertEqual(self.s.avatar, before)

    def test_stale_selection_and_unavailable_actions(self):
        self.toggle()
        before = deepcopy(self.s.avatar)
        self.send(STAR, TAN, True, eid=b"other")
        self.send(GROW, TAN, "1814", 4, eid=b"other")
        self.send(SWITCH, THIRD, eid=b"other")
        self.send("RolePrime.UpgradePrime", TAN, False)
        self.send("Reliquary.RequestResetAllSkill", TAN)
        self.send("Reliquary.UnlockTalentNode", TAN, 0)
        self.check_owner(OSIRIS)
        self.assertEqual(self.s.avatar, before)

    def test_mismatched_cost_is_not_charged(self):
        self.toggle()
        before = deepcopy(self.s.avatar)
        price = relics.growth

        def mismatch(role, low, high):
            cost = price(role, low, high)
            if role == TAN:
                cost[2000001] += 1
            return cost

        with patch.object(relics, "growth", mismatch):
            self.send(GROW, TAN, "1814", 4)
        self.assertEqual(self.s.avatar, before)
        self.assertEqual(self.s.relics.levels[OSIRIS][21], 3)

    def test_visible_card_charges_exactly_one_owner(self):
        self.toggle()
        for owner, old in ((OSIRIS, 3), (TAN, 1)):
            self.check_owner(owner)
            other = TAN if owner == OSIRIS else OSIRIS
            levels = deepcopy(self.s.relics.levels[other])
            items = self.s.avatar["items"].copy()
            cost = relics.growth(owner, old, old + 1)
            self.assertTrue(cost)
            for k, n in cost.items():
                self.assertGreater(n, 0)
                items[str(k)] -= n
            self.send(GROW, TAN, "1814", old + 1)
            self.assertEqual(self.s.relics.levels[owner][21], old + 1)
            self.assertEqual(self.s.relics.levels[other], levels)
            self.assertEqual(self.s.avatar["items"], items)
            self.assertIn(("Role.RoleSkillUp", TAN, "1814", old + 1), self.replies)
            self.assertIn((["Role_roleData", TAN, "reliquaryData", "levelData", 21], old + 1),
                          self.properties)
            self.send(GROW, TAN, "1814", old + 1)
            self.assertEqual(self.s.avatar["items"], items)
            self.assertEqual(self.replies.count(("Role.RoleSkillUp", TAN, "1814", old + 1)), 1)
            self.toggle()
        self.assertEqual((runtime / "portrait.levels").read_text("ascii").split(), ["4", "1", "1"])
        self.assertEqual(self.s.abilities.osiris.pve(1842), h113_values.LEVELS[4])

    def test_relic_positions_follow_their_owner(self):
        self.toggle()
        for place, button, skill in ((22, "1815", 1848), (1, "1816", 171)):
            with self.subTest(place=place):
                self.send(GROW, TAN, button, 2)
                self.assertEqual(self.s.relics.levels[TAN][place], 1)
                self.assertEqual(self.s.relics.levels[OSIRIS][place], 2)
                self.assertIn(("Role.RoleSkillUp", TAN, button, 2), self.replies)
                self.assertEqual(self.s.abilities.osiris.pve(skill), h113_values.LEVELS[2])
        self.assertEqual((runtime / "portrait.levels").read_text("ascii").split(), ["3", "2", "2"])

    def test_rejections_preserve_wallet_and_levels(self):
        self.toggle()
        before = deepcopy(self.s.relics.levels)
        budget = self.s.avatar["items"].copy()
        for args in [(OSIRIS, "1841", 4), (TAN, "1841", 4), (TAN, "1814", 0),
                     (TAN, "1814", 19), (TAN, "1814", 3)]:
            self.send(GROW, *args)
        self.assertEqual(self.s.avatar["items"], budget)
        self.s.avatar["items"].clear()
        self.send(GROW, TAN, "1814", 4)
        self.assertEqual(self.s.relics.levels, before)
        self.assertEqual(self.s.avatar["items"], {})
        self.assertFalse(any(r[0] == "Role.RoleSkillUp" for r in self.replies))

    def test_phoenix_contract_follows_the_wearer(self):
        self.toggle()
        actor = self.s.abilities.osiris
        self.assertNotIn(summons.WAR, actor.contracts.equipped())
        self.send(ART, TAN, 3, "piece")
        self.assertIn(summons.WAR, actor.contracts.equipped())
        # Complete QQ through the skill handler, then inspect the multiplier on
        # a synthetic target before the first collision.
        self.s.arrived = True
        energy = actor.energy
        for cid, skill in ((49, 1841), (50, 1842)):
            actor.event(1, {1: cid, 10: skill})
            actor.event(5, {1: cid, 57: 3})
        self.assertEqual(actor.energy, energy - 40)
        actor.event(2, {1: 51, 3: 50, 11: 984})
        actor.event(2, {1: 52, 3: 51, 11: 982})
        bird = actor._phoenix[50]
        source = bird["source"]
        self.assertEqual(source, summons.Source(PLAYER, OSIRIS, 50, 52, 1842))
        self.assertGreater(actor.contracts.factor(source, 1842, b"target", bird["born"]), 1.)
        self.assertIsNone(actor.contracts.factor(source, 1842, b"target", bird["expiry"]))
        actor.event(11, {1: 52})
        self.assertNotIn(50, actor._phoenix)
        self.s.arrived = False
        self.toggle()
        self.assertEqual(actor.contracts.equipped(), {})
        self.toggle()
        self.assertIn(summons.WAR, actor.contracts.equipped())

    def test_equipment_and_relogin(self):
        self.toggle()
        tan_gear = self.s.characters.equips[TAN].copy()
        self.send(PUT, "spare", TAN)
        self.send(ART, TAN, 3, "piece")
        self.assertIn("spare", self.s.characters.equips[OSIRIS].values())
        self.assertEqual(self.s.characters.equips[TAN], tan_gear)
        self.assertEqual(self.s.artifacts.wearers("piece"), [(OSIRIS, 3)])
        self.check_owner(OSIRIS)
        self.send(GROW, TAN, "1814", 4)
        self.toggle()
        self.check_owner(TAN)
        # Both direct and nested quick-equip requests must leave hidden items alone.
        self.send(PUT, "spare", TAN)
        self.send(ART + "Quick", THIRD, {3: "piece"})
        self.assertEqual(self.s.characters.equips[TAN], tan_gear)
        self.assertEqual(self.s.artifacts.wearers("piece"), [(OSIRIS, 3)])
        self.toggle()
        wallet = self.s.avatar["items"].copy()
        gate.DB.data = json.loads((runtime / "training.json").read_bytes())
        self.login()
        self.check_owner(OSIRIS)
        self.assertEqual(self.s.avatar["items"], wallet)
        self.assertEqual(self.s.relics.levels[TAN][21], 1)
        self.assertEqual(self.s.relics.levels[OSIRIS][21], 4)
        row = self.display["Role_roleData"][TAN]
        self.assertEqual(row["reliquaryData"]["levelData"][21], 4)
        self.assertIn("spare", row["equips"].values())
        self.assertEqual(row["artifactDict"][3], "piece")
        self.send("Artifact.PutOffArtifactFragment", TAN, 3)
        self.assertEqual(self.s.artifacts.wearers("piece"), [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("tables", type=Path)
    args = parser.parse_args()
    src = args.profile.resolve() / "server9"
    tables = args.tables.resolve()
    for path in (src / "panel10.py", src / "growth.py", src / "gate.py",
                 tables / "RoleData.json", tables / "ReliquaryData.json"):
        if not path.is_file():
            parser.error(f"Missing {path}")
    with tempfile.TemporaryDirectory(prefix="v12-check-") as tmp:
        root = Path(tmp).resolve()
        runtime = root / "runtime"
        runtime.mkdir(parents=True)
        server = root / "server9"
        server.mkdir()
        for path in src.glob("*.py"):
            if path.is_file() and not path.is_symlink():
                shutil.copyfile(path, server / path.name)
        for key in tuple(os.environ):
            if key.startswith("DRGATE_"):
                os.environ.pop(key)
        os.environ.update(DRGATE_DB=str(runtime / "training.json"), TAN_CASE="panel10",
                          DRGATE_OSIRIS_RANGE="1", DRGATE_SPACENO="0", DRGATE_SEASON="7")
        sys.path.insert(0, str(server))
        import gate
        import growth
        import h113_values
        import panel10
        import relics
        import rewards
        import summons
        gate.TABLES = str(tables)
        unittest.main(argv=sys.argv[:1], verbosity=2)
