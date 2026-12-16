![](https://img.shields.io/badge/python-3.7%2B-success)&nbsp;![](https://img.shields.io/github/license/joshua-d-miller/munki-promote)&nbsp;[![](https://github.com/joshua-d-miller/munki-promote/actions/workflows/tests.yml/badge.svg)](https://github.com/joshua-d-miller/munki-promote/actions/workflows/tests.yml)&nbsp;[![](https://img.shields.io/badge/docs-joshua--d--miller.com%2Fmunki--promote-blue)](https://joshua-d-miller.com/munki-promote/)

<img src="docs/images/icon.png" alt="munki-promote icon" width="96" align="right">

### munki-promote

`munkipromote` moves items in your Munki repo from one catalog to the next once they have gone unchanged for a set number of days: for example `testing` to `production` after 2 days, or through rings (`testing` to `ring1` to `production`).
- **Runs anywhere:** by hand, from cron or launchd, or on a schedule in CI (Jenkins, GitHub Actions and GitLab examples are included).
- **Works where your repo is:** a mounted share, the Munki server itself, or a git checkout, where an item's age comes from its last commit.
- **Tells you what happened:** posts a summary of each run, problems included, to Teams or Slack.

It is a single Python 3.7+ script with no dependencies beyond the standard library.

### Documentation
**[joshua-d-miller.com/munki-promote](https://joshua-d-miller.com/munki-promote/)**:

| | |
|---|---|
| [Get started](https://joshua-d-miller.com/munki-promote/getting-started/) | Get the script, write a config, dry run, run it |
| [Configuration](https://joshua-d-miller.com/munki-promote/configuration/) | Every config key, the command line, environment variables and exit codes |
| [Scheduling and CI](https://joshua-d-miller.com/munki-promote/scheduling/) | Jenkins, GitHub Actions, GitLab, cron and launchd |
| [Git-backed repos](https://joshua-d-miller.com/munki-promote/git-repos/) | How ages work in git, and promoting from CI with a push |
| [Notifications](https://joshua-d-miller.com/munki-promote/notifications/) | Teams and Slack webhooks |
| [Troubleshooting](https://joshua-d-miller.com/munki-promote/troubleshooting/) | Common problems, and makecatalogs on Linux |

### Quick start

```
munkipromote --config /path/to/munkipromote.json --repo /Volumes/munki_repo --dry-run
```

Start from [munkipromotetemplate.json](munkipromotetemplate.json), and keep the script and its config outside the folder your web server serves.

### Testing

```
python3 test_munkipromote.py
```

### Support
Find me on [MacAdmins Slack](https://macadmins.org). Please report security problems privately; see [SECURITY.md](SECURITY.md).

Released under the [MIT License](LICENSE).
