"""Run from a prepared roster directory. No client, sockets or player save."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
if not (HERE / "server/shared_card.py").is_file():
    raise SystemExit("Run the copy in the prepared roster profile after supplying the local CN tables.")
for key in tuple(os.environ):
    if key.startswith("DRGATE_"):
        del os.environ[key]
_scratch = tempfile.TemporaryDirectory(prefix="h113-roster-")
store = Path(_scratch.name)
os.environ.update(DRGATE_DB=str(store / "test.json"), DRGATE_OSIRIS_OWNER=str(store / "portrait.owner"),
                  DRGATE_RELIQUARY="113", DRGATE_SPACENO="0")
sys.path.insert(0, str(HERE / "server"))
import gate
import shared_card


class Roster(unittest.TestCase):
    def setUp(self):
        self.clk = patch.object(shared_card, "time", Mock())
        self.clock = self.clk.start().monotonic
        self.addCleanup(self.clk.stop)
        self.clock.return_value = 10.
        self.s = s = gate.GateSession(None, None, bytes(6))
        gate.DB.data["avatars"] = {"1": {"name": "Roster", "roleid": "1", "teamLevel": 20,
            "stars": ["h113", "h308"], "roles": {
                "h113": {"primeLevel": 2, "reliquaryData": {"levelData": {"21": 3}}},
                "h104": {"primeLevel": 1, "reliquaryData": {"levelData": {"21": 1}}}}}}
        s.log = Mock()
        s.call = Mock()
        s.entity_call, s.set_props, s.set_attr = Mock(), Mock(), Mock()
        s.list_append, s.list_pop = Mock(), Mock()
        s.area_create = Mock(return_value=b"player")
        s.avatar_login(1)
        s.settled = True
        self.login = s.area_create.call_args.args[1]

    def request(self, name, *args, eid=b"player"):
        self.s.on_game_entity_method({1: [eid], 3: [gate.pb_field(1, name.encode())],
                                      11: [gate.mpack.pack(list(args))]})

    def star(self):
        self.request("Role.SetStarRole", "h104", True)

    def owner(self, role):
        self.assertEqual(self.s.characters.role, role)
        self.assertEqual((store / "portrait.owner").read_text("ascii"), role)

    def test_one_visible_card_and_two_records(self):
        self.owner("h113")
        self.assertEqual(self.login["Role_roleID"], "h104")
        self.assertNotIn("h113", self.login["Role_roleData"])
        row = self.login["Role_roleData"]["h104"]
        self.assertEqual(row["reliquaryData"]["reliquaryID"], 113)
        self.assertEqual(row["reliquaryData"]["levelData"][21], 3)
        self.assertEqual(row["equips"], self.s.characters.equips["h113"])
        self.assertNotEqual(row["equips"], self.s.characters.equips["h104"])
        self.assertIn(1841, self.s.abilities.own)

    def test_round_trip_preserves_loadouts(self):
        before = deepcopy(self.s.characters.equips)
        self.star()
        self.owner("h104")
        self.assertNotIn(1841, self.s.abilities.own)
        self.s.set_attr.assert_any_call(b"player", ["Role_roleData", "h104", "reliquaryData", "reliquaryID"], 104)
        self.s.set_attr.assert_any_call(b"player", ["Role_roleData", "h104", "primeLevel"], 1)
        self.star()
        self.owner("h104")
        self.clock.return_value += 1.
        self.star()
        self.owner("h113")
        self.s.set_props.assert_any_call(b"player", {"Role_preSwitchRoleID": "h104"})
        self.s.set_attr.assert_any_call(b"player", ["Role_roleData", "h104", "reliquaryData", "reliquaryID"], 113)
        self.assertEqual(self.s.characters.equips, before)
        self.assertEqual(self.s.relics.levels["h104"][21], 1)
        self.assertEqual(self.s.relics.levels["h113"][21], 3)
        self.assertIn(1841, self.s.abilities.own)
        self.assertEqual(self.s.avatar["stars"], ["h113", "h308"])

    def test_third_character_and_stale_selection(self):
        self.request("Role.SwitchRole", "h104")
        self.owner("h113")
        self.request("Role.SwitchRole", "h308")
        self.owner("h308")
        self.request("Role.SwitchRole", "h113")
        self.owner("h308")
        self.request("Role.SwitchRole", "h104")
        self.owner("h104")
        self.request("Role.SwitchRole", "h308")
        self.clock.return_value += 1.
        self.star()
        self.owner("h113")

    def test_favorites_use_visible_indices(self):
        self.assertEqual(self.login["Role_starRoleList"], ["h308"])
        self.request("Role.SetStarRole", "h308", False)
        self.s.list_pop.assert_called_once_with(b"player", "Role_starRoleList", 0)
        self.assertEqual(self.s.avatar["stars"], ["h113"])
        self.request("Role.SetStarRole", "h308", True)
        self.s.list_append.assert_called_once_with(b"player", "Role_starRoleList", "h308")

    def test_loading_and_foreign_events(self):
        self.s.settled = False
        self.star()
        self.request("Role.SwitchRole", "h308")
        self.owner("h113")
        self.s.settled = True
        self.request("Role.SetStarRole", "h104", True, eid=b"elsewhere")
        self.request("Role.SetStarRole", "h113", True)
        self.owner("h113")

    def test_preview_cannot_charge_the_other_owner(self):
        before = deepcopy(self.s.avatar)
        self.s.relics.grow = Mock()
        self.s.characters.equip = Mock()
        self.request("Reliquary.TrySkillLevelUp", "h104", "1", 2)
        self.request("Backpack.PutOn", "test", "h104")
        self.s.relics.grow.assert_not_called()
        self.s.characters.equip.assert_not_called()
        self.assertEqual(self.s.avatar, before)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        _scratch.cleanup()
