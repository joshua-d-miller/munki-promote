'''Self-test: python3 test_munkipromote.py'''
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def write_plist(path, data, age_days):
    with open(path, 'wb') as f:
        plistlib.dump(data, f)
    old = time.time() - age_days * 86400
    os.utime(path, (old, old))


def read_catalogs(path):
    with open(path, 'rb') as f:
        return plistlib.load(f)['catalogs']


class MunkiPromoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        shutil.copy(os.path.join(HERE, 'munkipromote'), self.tmp)
        self.repo = os.path.join(self.tmp, 'repo')
        pkgsinfo = os.path.join(self.repo, 'pkgsinfo', 'apps')
        os.makedirs(pkgsinfo)
        self.p = lambda name: os.path.join(pkgsinfo, name)
        item = {'name': 'Firefox', 'version': '1', 'catalogs': ['testing']}
        write_plist(self.p('ff-old.plist'), item, age_days=5)
        write_plist(self.p('ff-new.plist'), dict(item, version='2'), 0)
        write_plist(self.p('chrome.plist'),
                    dict(item, name='Google Chrome'), 5)
        write_plist(self.p('other.plist'), dict(item, name='Zoom'), 5)
        write_plist(self.p('prod.plist'),
                    dict(item, catalogs=['production']), 5)
        write_plist(self.p('nocatalogs.plist'), {'name': 'Firefox'}, 5)
        with open(self.p('junk.txt'), 'w') as f:
            f.write('not a plist')
        # makecatalogs stub records that it ran
        self.marker = os.path.join(self.tmp, 'makecatalogs-ran')
        stub = os.path.join(self.tmp, 'makecatalogs')
        with open(stub, 'w') as f:
            f.write('#!/bin/sh\ntouch "{0}"\n'.format(self.marker))
        os.chmod(stub, 0o755)
        config = {
            'main': {'REPO': self.repo, 'MAKECATALOGS': stub,
                     'TEAMS_WEBHOOK': ''},
            'promotions': [
                # old-template style single comma string must still work
                {'TITLE': 'Critical', 'APPS': ['Firefox, Google Chrome'],
                 'TIME': 2, 'PROMOTE_FROM': 'testing',
                 'PROMOTE_TO': 'production'},
                {'TITLE': 'Broken', 'APPS': ['Zoom']},
                {'TITLE': 'BadTime', 'APPS': ['Zoom'], 'TIME': 'x',
                 'PROMOTE_FROM': 'testing', 'PROMOTE_TO': 'production'},
            ]}
        with open(os.path.join(self.tmp, 'munkipromote.json'), 'w') as f:
            json.dump(config, f)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_script(self):
        return subprocess.run(
            [sys.executable, os.path.join(self.tmp, 'munkipromote')],
            capture_output=True, text=True)

    def test_promotion(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])
        self.assertEqual(read_catalogs(self.p('chrome.plist')),
                         ['production'])
        self.assertEqual(read_catalogs(self.p('ff-new.plist')), ['testing'])
        self.assertEqual(read_catalogs(self.p('other.plist')), ['testing'])
        self.assertIn("Skipping promotion group 'Broken'", result.stdout)
        self.assertIn("Skipping promotion group 'BadTime'", result.stdout)
        self.assertTrue(os.path.exists(self.marker))

    def test_missing_repo_exits(self):
        shutil.rmtree(self.repo)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Is the repo mounted?', result.stderr)


if __name__ == '__main__':
    unittest.main()
