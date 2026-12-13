'''Self-test: python3 test_munkipromote.py'''
import http.server
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import threading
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

    def test_dry_run_says_would_be(self):
        result = self.run_script('--dry-run')
        self.assertIn('would be promoted', result.stdout)
        self.assertNotIn('were promoted', result.stdout)

    def test_makecatalogs_runs_even_when_nothing_promoted(self):
        # a failed rebuild must be repaired by the next run
        self.run_script()
        os.remove(self.marker)
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('No items', result.stdout)
        self.assertTrue(os.path.exists(self.marker))

    def test_makecatalogs_missing_interpreter_explained(self):
        stub = os.path.join(self.tmp, 'makecatalogs')
        with open(stub, 'w') as f:
            f.write('#!/nonexistent/munki-python\n')
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn('#!/nonexistent/munki-python', result.stdout)

    def test_problems_sent_in_notification(self):
        posts = []

        class Hook(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                posts.append(json.loads(self.rfile.read(
                    int(self.headers['Content-Length']))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Hook)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.config['main']['MAKECATALOGS'] = '/nonexistent/makecatalogs'
        self.config['promotions'].append({'TITLE': 'Broken'})
        self.write_config()
        result = self.run_script(env={
            'NO_PROXY': '127.0.0.1',
            'MUNKIPROMOTE_TEAMS_WEBHOOK':
                'http://127.0.0.1:{0}/hook'.format(server.server_port)})
        self.assertEqual(result.returncode, 1)
        text = posts[0]['text']
        self.assertIn('Google Chrome - 1', text)  # promotions still listed
        self.assertIn('Problems', text)
        self.assertIn("'Broken'", text)
        self.assertIn('makecatalogs failed', text)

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


class GitRepoTest(MunkiPromoteTest):
    """Same fake repo, but the Munki repo is a git repo whose files were
    just checked out, so every file time is 'now'. Ages must come from
    commit dates."""
    in_subfolder = False

    def git(self, *args, days_ago=0):
        date = '@{0} +0000'.format(int(time.time() - days_ago * 86400))
        subprocess.run(
            ['git', '-C', self.git_root, '-c', 'user.name=t',
             '-c', 'user.email=t@example.com'] + list(args),
            check=True, capture_output=True,
            env=dict(os.environ, GIT_AUTHOR_DATE=date,
                     GIT_COMMITTER_DATE=date))

    def setUp(self):
        super().setUp()
        self.git_root = self.tmp if self.in_subfolder else self.repo
        self.git('init', '-q')
        old = [os.path.relpath(self.p(n), self.git_root) for n in os.listdir(
            os.path.dirname(self.p('x'))) if n != 'ff-new.plist']
        self.git('add', *old)
        self.git('commit', '-q', '-m', 'old', days_ago=5)
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'new', days_ago=0)
        # simulate a fresh checkout: every file time is now
        for name in os.listdir(os.path.dirname(self.p('x'))):
            os.utime(self.p(name), None)

    def test_untracked_file_uses_file_time(self):
        write_plist(self.p('untracked.plist'),
                    {'name': 'Firefox', 'version': '3',
                     'catalogs': ['testing']}, age_days=5)
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(read_catalogs(self.p('untracked.plist')),
                         ['production'])

    def test_chained_groups_promote_once_per_run(self):
        self.config['promotions'] = [
            {'TITLE': 'Ring1', 'APPS': ['Firefox'], 'TIME': 2,
             'PROMOTE_FROM': 'testing', 'PROMOTE_TO': 'ring1'},
            {'TITLE': 'Prod', 'APPS': ['Firefox'], 'TIME': 2,
             'PROMOTE_FROM': 'ring1', 'PROMOTE_TO': 'production'}]
        self.write_config()
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')), ['ring1'])

    def test_shallow_clone_refused(self):
        shallow = os.path.join(self.tmp, 'shallow')
        subprocess.run(['git', 'clone', '-q', '--depth', '1',
                        'file://' + self.git_root, shallow], check=True)
        result = self.run_script('--repo', os.path.join(
            shallow, os.path.relpath(self.repo, self.git_root)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('shallow git clone', result.stderr)


class GitSubfolderRepoTest(GitRepoTest):
    """Recommended layout: the Munki repo (web root) is a subfolder of the
    git repo, with munkipromote and its config outside it."""
    in_subfolder = True


if __name__ == '__main__':
    unittest.main()
