"""
===============================================================================
 munki-promote | Tests | test_munkipromote.py
===============================================================================
 Version:   2.0.0
 Author:    Joshua D. Miller, Claude
 Created:   2026-12-10
 Updated:   2026-12-16

 Purpose:
     Self-test for munkipromote, run offline against throwaway Munki
     repos: promotions and rings, dry runs, config mistakes, exit codes,
     makecatalogs failures, git-backed repos (commit dates, uncommitted
     edits, shallow clones, a repo in a subfolder) and the Teams and Slack
     messages against local fake webhook servers that reject anything off-
     spec. CI runs it on Linux and macOS.

 Usage:
     python3 test_munkipromote.py        # all tests
     python3 test_munkipromote.py -v     # each test by name
===============================================================================
 CHANGELOG
===============================================================================
 Version   Date         Author    Description
 -------   ----------   -------   --------------------------------------------
 2.0.0     2026-12-16   joshua    A promotions entry that isn't an object; a
                        claude    git repo with no commits; uncommitted
                                  promotions wait for the next ring; the
                                  makecatalogs stub is owner-only.

                                  New header and section style.
 2.0.0     2026-12-13   joshua    Fake Teams and Slack webhook servers;
                        claude    makecatalogs on every run; problems in the
                                  message; dry-run wording.
 2.0.0     2026-12-12   joshua    CI options and exit codes; every test also
                        claude    runs on a git repo and on a git repo with
                                  the Munki repo in a subfolder.
 2.0.0     2026-12-10   joshua    New file.
                        claude
===============================================================================
"""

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

# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::: #
# ----------- #
# | Helpers | #
# ----------- #
# Write a pkginfo with a chosen age, read its catalogs back, and pull the #
# text out of a Teams card.                                               #
HERE = os.path.dirname(os.path.abspath(__file__))


def write_plist(path, data, age_days):
    with open(path, 'wb') as f:
        plistlib.dump(data, f)
    old = time.time() - age_days * 86400
    os.utime(path, (old, old))


def read_catalogs(path):
    with open(path, 'rb') as f:
        return plistlib.load(f)['catalogs']


def card_text(payload):
    """All TextBlock text of a Teams Adaptive Card message, one per line."""
    return '\n'.join(block['text'] for block in
                     payload['attachments'][0]['content']['body'])


# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::: #
# ----------------- #
# | Fake webhooks | #
# ----------------- #
# Local stand-ins for Teams (Workflows and older connectors) and Slack.   #
# They accept only each service's documented message format and answer    #
# like the real ones, errors in a 200 reply included.                     #
def teams_payload_error(payload):
    """Why Teams would reject payload, per Microsoft's documented
    Adaptive Card message format, or None if it is valid."""
    if not isinstance(payload, dict) or payload.get('type') != 'message':
        return '"type" must be "message"'
    attachments = payload.get('attachments')
    if not isinstance(attachments, list) or not attachments:
        return '"attachments" must be a non-empty list'
    for attachment in attachments:
        if (attachment.get('contentType') !=
                'application/vnd.microsoft.card.adaptive'):
            return 'contentType must be an Adaptive Card'
        card = attachment.get('content') or {}
        if card.get('type') != 'AdaptiveCard' or not card.get('version'):
            return 'content must be an AdaptiveCard with a version'
        for element in card.get('body', []):
            if element.get('type') == 'TextBlock' and not element.get('text'):
                return 'TextBlock without text'
    return None


class FakeWebhooks(http.server.HTTPServer):
    """Local stand-in for Teams and Slack incoming webhooks. Each path acts
    like one kind of endpoint; posts records the JSON received per path."""

    def __init__(self):
        self.posts = {}
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers['Content-Length']))
                try:
                    payload = json.loads(raw)
                except ValueError:
                    return self.reply(400, 'invalid_payload')
                server.posts[self.path] = payload
                if self.path == '/slack-ratelimited':
                    return self.reply(429, '')
                if self.path == '/teams-throttled':
                    # Connectors report throttling in a 200 response body
                    return self.reply(200, 'Microsoft Teams endpoint '
                                      'returned HTTP error 429')
                if self.path.startswith('/teams'):
                    error = teams_payload_error(payload)
                    if error:
                        return self.reply(400, error)
                    if self.path == '/teams-connector':
                        return self.reply(200, '1')
                    return self.reply(202, '')
                if not isinstance(payload.get('text'), str) or not payload[
                        'text'].strip():
                    return self.reply(400, 'no_text')
                return self.reply(200, 'ok')

            def reply(self, status, body):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body.encode('utf-8'))

            def log_message(self, *args):
                pass

        super().__init__(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def env(self, teams=None, slack=None):
        base = 'http://127.0.0.1:{0}'.format(self.server_port)
        env = {'NO_PROXY': '127.0.0.1'}
        if teams:
            env['MUNKIPROMOTE_TEAMS_WEBHOOK'] = base + teams
        if slack:
            env['MUNKIPROMOTE_SLACK_WEBHOOK'] = base + slack
        return env


# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::: #
# -------------- #
# | Plain repo | #
# -------------- #
# A Munki repo in an ordinary folder, as on a file share: item ages are   #
# file times. Every test here runs again on the git layouts below.        #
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
        os.chmod(stub, 0o700)  # owner only: nobody else needs to run it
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

    def start_webhooks(self):
        server = FakeWebhooks()
        self.addCleanup(server.shutdown)
        return server

    def test_teams_and_slack_both_sent(self):
        hooks = self.start_webhooks()
        result = self.run_script(env=hooks.env(teams='/teams-workflow',
                                               slack='/slack'))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(hooks.posts), ['/slack', '/teams-workflow'])
        teams = card_text(hooks.posts['/teams-workflow'])
        self.assertIn('Munki-Promote Run', teams)
        self.assertIn('• Google Chrome - 1', teams)
        slack = hooks.posts['/slack']['text']
        self.assertTrue(slack.startswith('*Munki-Promote Run'), slack)
        self.assertIn('• Google Chrome - 1', slack)

    def test_teams_legacy_connector_accepted(self):
        hooks = self.start_webhooks()
        result = self.run_script(env=hooks.env(teams='/teams-connector'))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_teams_error_in_200_body_fails_run(self):
        hooks = self.start_webhooks()
        result = self.run_script(env=hooks.env(teams='/teams-throttled'))
        self.assertEqual(result.returncode, 1)
        self.assertIn('HTTP error 429', result.stdout)

    def test_slack_rate_limited_fails_run(self):
        hooks = self.start_webhooks()
        result = self.run_script(env=hooks.env(slack='/slack-ratelimited'))
        self.assertEqual(result.returncode, 1)
        self.assertIn('Could not send Slack notification', result.stdout)

    def test_slack_escapes_control_characters(self):
        write_plist(self.p('att.plist'), {'name': 'AT&T <VPN>',
                                          'version': '2',
                                          'catalogs': ['testing']}, 5)
        self.config['promotions'][0]['APPS'].append('AT&T <VPN>')
        self.write_config()
        hooks = self.start_webhooks()
        self.run_script(env=hooks.env(slack='/slack'))
        self.assertIn('AT&amp;T &lt;VPN&gt; - 2',
                      hooks.posts['/slack']['text'])

    def test_problems_sent_in_notification(self):
        hooks = self.start_webhooks()
        self.config['main']['MAKECATALOGS'] = '/nonexistent/makecatalogs'
        self.config['promotions'].append({'TITLE': 'Broken'})
        self.write_config()
        result = self.run_script(env=hooks.env(teams='/teams-workflow',
                                               slack='/slack'))
        self.assertEqual(result.returncode, 1)
        for text in (card_text(hooks.posts['/teams-workflow']),
                     hooks.posts['/slack']['text']):
            self.assertIn('Google Chrome - 1', text)  # promotions listed
            self.assertIn('Problems', text)
            self.assertIn("'Broken'", text)
            self.assertIn('makecatalogs failed', text)

    def test_webhook_from_env_failure_fails_run(self):
        # port 9 (discard) on localhost refuses connections
        result = self.run_script(
            env={'MUNKIPROMOTE_TEAMS_WEBHOOK': 'http://127.0.0.1:9/hook'})
        self.assertEqual(result.returncode, 1)
        self.assertIn('Could not send Teams notification', result.stdout)

    def test_promotions_entry_not_an_object(self):
        self.config['promotions'].append('Firefox')
        self.write_config()
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Skipping promotion entry 'Firefox'", result.stdout)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])

    def test_git_repo_without_commits_uses_file_times(self):
        if type(self) is not MunkiPromoteTest:
            self.skipTest('needs a plain folder, not an existing git repo')
        subprocess.run(['git', 'init', '-q', self.repo], check=True)
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')),
                         ['production'])

    def test_missing_repo_exits(self):
        shutil.rmtree(self.repo)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Is the repo mounted?', result.stderr)


# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::: #
# ------------- #
# | Git repos | #
# ------------- #
# The same tests on a git repo whose files were all just checked out, so  #
# ages must come from commit dates; then with the Munki repo in a         #
# subfolder, the recommended layout.                                      #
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

    def test_uncommitted_promotion_waits_for_next_ring(self):
        # Live clone, promotions not committed: the ring1 clock must start
        # at the promotion, not at the item's old commit date
        self.config['promotions'] = [
            {'TITLE': 'Ring1', 'APPS': ['Firefox'], 'TIME': 2,
             'PROMOTE_FROM': 'testing', 'PROMOTE_TO': 'ring1'},
            {'TITLE': 'Prod', 'APPS': ['Firefox'], 'TIME': 2,
             'PROMOTE_FROM': 'ring1', 'PROMOTE_TO': 'production'}]
        self.write_config()
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(read_catalogs(self.p('ff-old.plist')), ['ring1'])
        self.assertEqual(self.run_script().returncode, 0)  # next day's run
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


# ::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::: #
# ------- #
# | Run | #
# ------- #
# Run every test with unittest's own options, e.g. -v.                    #
if __name__ == '__main__':
    unittest.main()
