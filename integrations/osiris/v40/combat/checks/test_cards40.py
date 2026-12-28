"""Build the real V40 UI rows without a client, UI host or network."""
import os
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab
import cn113
import hud_rows22
import relic35
import roster18


class Cards(unittest.TestCase):
    def test_whole_profile_display(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        def view(name):
            return cn113.local_table(name, lab.base(name))
        with patch.object(lab.gate, "game_table", side_effect=view), \
             patch.object(cn113, "_appearance_rows") as receive:
            cn113.register(SimpleNamespace(log=lambda msg: None))
        receive.assert_called_once()
        values = receive.call_args.args[1]
        role = values["RoleData"][0][2]
        book = values["ReliquaryData"][0][2]
        self.assertEqual((role["roleId"], role["charid"], role["ghostID"]), ("h113", "a113", 6110113))
        self.assertEqual((book["weaponID"], book["reliquaryID"]), ("relic113", 113))
        self.assertEqual(lab.base("RoleData")["h104"], view("RoleData")["h104"])
        items = {key: row["name"] for _, key, row in values["ItemData"]}
        self.assertEqual(set(items), {4300113, 4310113, 4320113, 6110113})
        if os.environ["H113_LANG"] == "en":
            self.assertEqual((role["name"], book["name"], items[6110113]),
                             ("Osiris", "Book of the Dead", "Sagira"))
            self.assertEqual(hud_rows22.LABELS["law"].name, "Time Echo")
        else:
            self.assertEqual((role["name"], book["name"], items[6110113]),
                             ("奥西里斯", "亡者之书", "萨吉拉"))
            self.assertEqual(hud_rows22.LABELS["law"].name, "时间分身")

    def test_owners_and_links(self):
        values = lab.rows()
        hud_rows22.apply(values)
        roster18.validate_rows(values, roster18.OSIRIS)
        self.assertEqual(len(values["SkillLite/SkillInfo"]), 27)
        self.assertEqual(len(values["SkillUILinkData"]), 23)
        self.assertEqual(len(values[hud_rows22.TABLE]), 9)
        self.assertEqual(values["RoleData"][0][2]["roleId"], "h113")
        book = values["ReliquaryData"][0][2]
        self.assertEqual(str(book["superAbility"]), "171")
        self.assertFalse(book.get("skillPairDict"))
        self.assertNotEqual(lab.table("RoleData")["h104"]["charid"], "a113")
        self.assertTrue(cn113.enabled())

    def test_echo_tip_in_battle(self):
        trial = lab.Lab()
        trial.a.tip("律法    时间分身  4秒")
        _, action, args = trial.calls[-1]
        self.assertEqual(action, "ShowTips")
        self.assertIn("Time Echo" if os.environ["H113_LANG"] == "en" else "时间分身", args[0])

    def test_selected_locale(self):
        title = relic35.CARDS[171]["tipTitle"]
        if os.environ["H113_LANG"] == "en":
            self.assertNotIn("神剑", title)
            self.assertIn("Horus", title)
        else:
            self.assertEqual(title, "黎明神剑/荷鲁斯之眼")


if __name__ == "__main__":
    unittest.main()
