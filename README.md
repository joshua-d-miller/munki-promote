Munki Promote
=============

`munkipromote` moves items in your Munki repo from one catalog to the next once they have gone unchanged for a set number of days: for example `testing` to `production` after 2 days, or through rings (`testing` to `ring1` to `production`). Run it by hand, from cron or launchd, or on a schedule in CI. It can post a summary of each run to Teams or Slack.

Requirements
------------

**munki** - Obviously

**Python 3.7+** - The script runs with `python3` on your `PATH`. On a Mac with Munki installed you can use Munki's bundled Python instead: `/usr/local/munki/munki-python munkipromote`

**Access to your Munki repo** - mounted (SMB/NFS), local on the Munki server, or a git checkout

**makecatalogs** - Munki's `makecatalogs` starts with `#!/usr/local/munki/munki-python`, which only exists where Munki is installed. On a Linux server, point `MAKECATALOGS` at a small wrapper that runs it with a Python you have, for example:

```
#!/bin/sh
exec python3 /opt/munki/code/client/makecatalogs "$@"
```

Setup
-----

Copy the munkipromotetemplate.json as munkipromote.json and configure the variables:
```
{
  "main": {
    "REPO" : "/Volumes/munki/repo", <-- Your Munki Repo Location Here
    "MAKECATALOGS" : null, <-- Your makecatalogs location if not /usr/local/munki/makecatalogs
    "TEAMS_WEBHOOK": "", <-- Teams Workflows (or older connector) webhook URL, if you want a Teams message
    "SLACK_WEBHOOK": "" <-- Slack incoming webhook URL, if you want a Slack message
  },
  "promotions": [
    {
      "TITLE" : "Critical", <-- Title of your promotion group
      "APPS" : ["Google Chrome", "Firefox"], <-- Munki item names to promote, each in its own quotes
      "TIME" : 2, <-- The amount of days the file has not been modified to signal promotion
      "PROMOTE_FROM" : "testing", <-- Catalog to Promote from
      "PROMOTE_TO" : "production" <-- Catalog to Promote to
    }
  ]
}
```

How it works
------------

For each promotion group, any pkginfo in `PROMOTE_FROM` whose file has not been modified for `TIME` days has its catalogs set to `PROMOTE_TO`. `makecatalogs` then runs on every run (except dry runs), even when nothing was promoted, so a run that failed to rebuild the catalogs is fixed by the next one. Groups with missing or invalid settings are skipped with a message, and the run reports a failure.

For rings, add one group per step. An item moves at most one step per run, and promoting it resets its clock, so it then waits the next group's `TIME` in its new catalog:

```
"promotions": [
  {"TITLE": "Ring 1", "APPS": ["Firefox"], "TIME": 2,
   "PROMOTE_FROM": "testing", "PROMOTE_TO": "ring1"},
  {"TITLE": "Production", "APPS": ["Firefox"], "TIME": 5,
   "PROMOTE_FROM": "ring1", "PROMOTE_TO": "production"}
]
```

Age is the pkginfo file's modification time, so copying the repo (for example with rsync) resets the clock for every item. Git repos use commit dates instead; see below.

Usage
-----

```
munkipromote [--config PATH] [--repo PATH] [--dry-run]
```

- `--config` - config file to use (default: `munkipromote.json` next to the script)
- `--repo` - Munki repo path; overrides `REPO` in the config
- `--dry-run` - show what would be promoted without changing anything, running makecatalogs or sending notifications
- `MUNKIPROMOTE_TEAMS_WEBHOOK` and `MUNKIPROMOTE_SLACK_WEBHOOK` - environment variables; override `TEAMS_WEBHOOK` and `SLACK_WEBHOOK` in the config so webhook URLs can live in your CI's secret store. Set either, both or neither.

The script exits with `1` if anything failed (a promotion group with bad settings, a pkginfo that couldn't be written, makecatalogs, or a Teams or Slack notification), so a CI job shows as failed. Other promotion groups still run, and the Teams and Slack messages list the problems under the promotions.

Notifications
-------------

- **Teams** gets an Adaptive Card message. For a webhook URL, in your channel open **Workflows** and use the template *Post to a channel when a webhook request is received*. Older Office 365 Connector webhook URLs accept the same message.
- **Slack** gets a plain text message. Create a Slack app with **Incoming Webhooks** turned on and add a webhook for your channel.

Webhook URLs work like passwords: anyone with the URL can post to your channel. Keep them in your CI's secret store, not in a config file in the Munki repo.

Running in CI
-------------

Run munkipromote on a schedule from CI, on a runner or agent that has the Munki repo locally or mounted (for example on the Munki server itself). Keep `munkipromote` and your `munkipromote.json` in a git repo the job checks out. Ready-to-copy examples are in [`examples/`](examples):

- [`Jenkinsfile`](examples/Jenkinsfile) - weekday cron trigger, no concurrent builds, `DRY_RUN` parameter
- [`github-actions.yml`](examples/github-actions.yml) - schedule plus a manual "Run workflow" button with a dry-run option, on a self-hosted runner
- [`gitlab-ci.yml`](examples/gitlab-ci.yml) - pipeline schedule on a tagged runner

Each example stops two runs from overlapping. Edit the repo path and the runner label to match your setup.

Munki repos stored in git
-------------------------

If the Munki repo is a git repo, an item's age is the date of the last commit that changed its pkginfo, not the file's modification time (a checkout resets those). Untracked pkginfo files, and files with uncommitted changes (for example promotions in a live clone that nobody committed yet), use their file time. This needs the full history: the script refuses to run on a shallow clone, where every item would look as old as the one fetched commit.

Keep `munkipromote` and its config out of the folder your web server serves, or clients can download them. In a git repo, put the Munki repo in a subfolder and serve only that:

```
.github/workflows/munkipromote.yml
munkipromote/munkipromote
munkipromote/munkipromote.json
repo/                      <- Munki repo, the only folder served
  catalogs/ manifests/ pkgs/ pkgsinfo/ ...
```

Serving only `repo/` also keeps `.git` (your whole history) and `.github` off the web. If you can't change the layout, deny those paths in your web server or leave them out of your sync to the server.

[`github-actions-git-repo.yml`](examples/github-actions-git-repo.yml) uses this layout: full checkout, promote, then commit and push the changed `repo/pkgsinfo` and `repo/catalogs`. Your server then picks the change up the way it already does (pull, sync or deploy).

If CI runs as a different user from the repo's owner, git may refuse to read it ("dubious ownership"). The script then warns and falls back to file times; fix it with `git config --global --add safe.directory /path/to/repo` for the CI user.

Testing
-------

```
python3 test_munkipromote.py
```

Notes
-----

Please keep in mind that this is a proof of concept and may not work in your environment. Feel free to contact me on [MacAdmins Slack](https://macadmins.org)

Please report security problems privately; see [SECURITY.md](SECURITY.md).

Released under the [MIT License](LICENSE).
