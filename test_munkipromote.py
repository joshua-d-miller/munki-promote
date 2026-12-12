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
        self.config = {
            'main': {'REPO': self.repo, 'MAKECATALOGS': stub,
                     'TEAMS_WEBHOOK': ''},
            'promotions': [
                # old-template style single comma string must still work
                {'TITLE': 'Critical', 'APPS': ['Firefox, Google Chrome'],
                 'TIME': 2, 'PROMOTE_FROM': 'testing',
                 'PROMOTE_TO': 'production'},
            ]}
        self.write_config()

    def write_config(self, path=None):
        path = path or os.path.join(self.tmp, 'munkipromote.json')
        with open(path, 'w') as f:
            json.dump(self.config, f)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_script(self, *args, env=None):
        return subprocess.run(
            [sys.executable, os.path.join(self.tmp, 'munkipromote')] +
            list(args), capture_output=True, text=True,
            env=dict(os.environ, **(env or {})))

    def assert_untouched(self):
        for name in ('ff-old.plist', 'chrome.plist', 'ff-new.plist'):
            self.assertEqual(read_catalogs(self.p(name)), ['testing'])
        self.assertFalse(os.path.exists(self.marker))

    def test_promotion(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])
        self.assertEqual(read_catalogs(self.p('chrome.plist')),
                         ['production'])
        self.assertEqual(read_catalogs(self.p('ff-new.plist')), ['testing'])
        self.assertEqual(read_catalogs(self.p('other.plist')), ['testing'])
        self.assertTrue(os.path.exists(self.marker))

    def test_broken_groups_fail_but_others_run(self):
        self.config['promotions'] += [
            {'TITLE': 'Broken', 'APPS': ['Zoom']},
            {'TITLE': 'BadTime', 'APPS': ['Zoom'], 'TIME': 'x',
             'PROMOTE_FROM': 'testing', 'PROMOTE_TO': 'production'}]
        self.write_config()
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Skipping promotion group 'Broken'", result.stdout)
        self.assertIn("Skipping promotion group 'BadTime'", result.stdout)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])

    def test_dry_run_changes_nothing(self):
        result = self.run_script('--dry-run')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Firefox', result.stdout)
        self.assert_untouched()

    def test_config_and_repo_options(self):
        # CI style: config elsewhere, no REPO in it, repo given on the CLI
        del self.config['main']['REPO']
        other = os.path.join(self.tmp, 'ci-config.json')
        self.write_config(other)
        os.remove(os.path.join(self.tmp, 'munkipromote.json'))
        result = self.run_script('--config', other, '--repo', self.repo)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])

    def test_makecatalogs_failure_fails_run(self):
        self.config['main']['MAKECATALOGS'] = '/nonexistent/makecatalogs'
        self.write_config()
        self.assertEqual(self.run_script().returncode, 1)

    def test_webhook_from_env_failure_fails_run(self):
        # port 9 (discard) on localhost refuses connections
        result = self.run_script(
            env={'MUNKIPROMOTE_TEAMS_WEBHOOK': 'http://127.0.0.1:9/hook'})
        self.assertEqual(result.returncode, 1)
        self.assertIn('Could not send Teams notification', result.stdout)

    def test_missing_repo_exits(self):
        shutil.rmtree(self.repo)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Is the repo mounted?', result.stderr)


if __name__ == '__main__':
    unittest.main()
