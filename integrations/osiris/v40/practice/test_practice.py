"""Exercise both language switches and practice-save isolation without a client."""
from pathlib import Path
from unittest.mock import patch
import json
import os
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'locale')]
from tips_en40 import localized_tip
from seed import seed
from run import parse, launch_data


class Practice(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = self.profile = Path(tmp.name).resolve() / 'local/roster113/play_avatar16'
        for name in ('restore', 'runtime/tables', 'server_hand23'):
            (p/name).mkdir(parents=True)
        for name, key in [('RoleData','h113'), ('ReliquaryData','113')]:
            (p/'runtime/tables'/(name+'.json')).write_text(json.dumps({key:{}}))
        self.probe = p/'restore/probe.json'
        self.probe.write_text(json.dumps({'avatars': {'1': dict(roleid=1, name='Test', createTime=1,
                                      role='h104', roles={'h104':{'level':7}})}}))

    def test_growth(self):
        before = self.probe.read_bytes()
        seed(self.profile, True)
        with self.assertRaises(FileExistsError):
            seed(self.profile, True)
        self.assertEqual(self.probe.read_bytes(), before)
        data = json.loads((self.profile/'runtime/training_hand23_growth.json').read_bytes())
        avatar = data['avatars']['1']
        self.assertEqual(avatar['roles']['h104'], {'level':7})
        lv = avatar['roles']['h113']['reliquaryData']['levelData']
        self.assertEqual([lv[k] for k in ('21','22','1','66')], [3,1,1,0])
        self.assertFalse((self.profile/'runtime/training_hand23.json').exists())

    def test_env(self):
        for variant in ('full','growth'):
            name = 'training_hand23' + ('_growth' if variant == 'growth' else '') + '.json'
            (self.profile/'runtime'/name).write_text('{}')
            for lang in ('en','cn'):
                opts = [str(self.profile)] + (['--growth'] if variant == 'growth' else [])
                if lang == 'cn':
                    opts.extend(['--lang', 'cn'])
                with patch.dict(os.environ, DRGATE_DB='unrelated', H113_TALENTS39='1'):
                    env, args, save = launch_data(parse(opts))
                self.assertEqual(save.name, name)
                self.assertEqual(env['DRGATE_DB'], str(save))
                self.assertEqual((env['H113_LANG'], env['H113_VARIANT']), (lang, variant))
                self.assertEqual(env['H113_TALENTS40'], '1')
                self.assertEqual(env['H113_TALENTS39'], '0')
                self.assertEqual(env['DRGATE_SPACENO'], '9982')

    def test_tips(self):
        cases = [('弱点击破  剩余 4    清算 2    投影 +4', 'Weak point broken'),
                 ('律法    时间分身  4秒','Time Echo'),
                 ('普通焚·影    1.2秒后可强化    投影 31/200', 'Empowers in 1.2s'),
                 ('烈日投影不足 12/40，射击命中或等待回复', '12/40'),
                 ('禁·凤  生命 +34  光盾 +11    持续治疗 8秒    精准可续时', 'Overshield'),
                 ('禁 · 影 7米索敌    投影 80/200    清算 3', '7m')]
        for cn, part in cases:
            with patch.dict(os.environ, H113_TALENTS40='1', H113_LANG='en'):
                self.assertIn(part, localized_tip(cn))
            with patch.dict(os.environ, H113_TALENTS40='1', H113_LANG='cn'):
                self.assertEqual(localized_tip(cn), cn)
            with patch.dict(os.environ, H113_TALENTS40='0', H113_LANG='en'):
                self.assertEqual(localized_tip(cn), cn)


if __name__ == '__main__':
    unittest.main()
