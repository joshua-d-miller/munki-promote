# Configuration

munki-promote reads one JSON file: `munkipromote.json` next to the script, or the file you pass with `--config`.

## `main`

| Key | Default | Meaning |
|---|---|---|
| `REPO` | (required) | Path to your Munki repo. `--repo` overrides it. |
| `MAKECATALOGS` | `/usr/local/munki/makecatalogs` | Path to Munki's `makecatalogs`. On Linux, see [makecatalogs on Linux](troubleshooting.md#makecatalogs-on-linux). |
| `TEAMS_WEBHOOK` | (none) | Teams webhook URL. Better set as an environment variable; see [Notifications](notifications.md). |
| `SLACK_WEBHOOK` | (none) | Slack incoming webhook URL. Same advice. |

`main` can be left out entirely when you pass `--repo` and use the defaults.

## `promotions`

A list of promotion groups. Each one needs every key:

| Key | Example | Meaning |
|---|---|---|
| `TITLE` | `"Ring 1"` | A name for the group, used in the output and messages. |
| `APPS` | `["Firefox", "GoogleChrome"]` | Munki item names (the pkginfo `name` key). Older configs with one comma-separated string, `["Firefox, GoogleChrome"]`, still work. |
| `TIME` | `2` | Days an item must go unchanged before it moves. |
| `PROMOTE_FROM` | `"testing"` | The catalog items move out of. |
| `PROMOTE_TO` | `"ring1"` | The catalog items move into. The item's catalogs become exactly this one. |

A group with a missing key or a `TIME` that isn't a number is skipped with a message, the other groups still run, and the run exits with `1`.

### How an item's age is measured

- **On a share or a local folder:** the pkginfo file's modification time. Copying the repo (rsync, a backup restore) resets it.
- **In a git repo:** the date of the last commit that changed the pkginfo. Files with uncommitted changes, and untracked files, use their modification time. See [Git-backed repos](git-repos.md).

### Rings

Add one group per step. Promoting an item changes its pkginfo, which starts its clock again, so in one run an item moves at most one step, and it then waits the next group's `TIME`. With the example in [Get started](getting-started.md), an item spends 2 days in `testing`, then 5 in `ring1`, then reaches `production`.

## Command line

```text
munkipromote [--config PATH] [--repo PATH] [--dry-run]
```

| Option | Meaning |
|---|---|
| `--config PATH` | The config file. Default: `munkipromote.json` next to the script. |
| `--repo PATH` | The Munki repo. Overrides `REPO`. |
| `--dry-run` | Show what would be promoted. Changes no files, doesn't run `makecatalogs` and sends no notifications. |

## Environment variables

| Variable | Meaning |
|---|---|
| `MUNKIPROMOTE_TEAMS_WEBHOOK` | Overrides `TEAMS_WEBHOOK`. |
| `MUNKIPROMOTE_SLACK_WEBHOOK` | Overrides `SLACK_WEBHOOK`. |

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Everything worked (including "nothing to promote"). |
| `1` | Something failed: a group was skipped, a pkginfo couldn't be written, `makecatalogs` failed, or a notification couldn't be sent. Everything else still ran. The message says what. |

The run stops before changing anything, also with a non-zero code, when the config can't be read, the repo isn't there, or a git repo is a shallow clone.
