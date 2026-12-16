# munki-promote

![munki-promote icon](images/icon.png){ align=right width=120 }

**munki-promote moves items in your Munki repo from one catalog to the next once they have gone unchanged for a set number of days,** so new software reaches a few Macs first and everyone else later, without anyone editing pkginfo files by hand.

## What it does

- **Promotes on a schedule.** Each promotion group names the items, the catalog they move from, the catalog they move to, and how many days they wait. Chain groups for rings: `testing` → `ring1` → `production`.
- **Moves an item one step per run,** and promoting it starts its clock again, so it always waits its full time in each ring.
- **Rebuilds the catalogs** with `makecatalogs` on every run, so a failed rebuild is fixed by the next one.
- **Works where your repo is:** a mounted share, the Munki server itself, or a git repository, where an item's age comes from its last commit.
- **Fits in CI.** `--dry-run` shows what would move, and any failure makes the run exit with `1`, so the job turns red. Examples for Jenkins, GitHub Actions and GitLab are included.
- **Tells you what happened** in Teams or Slack, problems included.

## At a glance

```console
$ munkipromote --config munkipromote.json --repo /Volumes/munki/repo --dry-run
Dry run: nothing will be changed.

The following items defined in Ring 1 would be promoted to the ring1 catalog from the testing catalog...

Name                                              Version
----                                              -------
Firefox                                           120.0
GoogleChrome                                      119.0

No items defined in Production would be promoted to the production catalog from the ring1 catalog...
```

## Where to start

| If you want to… | Read |
|---|---|
| Set it up for the first time | [Get started](getting-started.md) |
| Look up a setting or option | [Configuration](configuration.md) |
| Run it every day | [Scheduling and CI](scheduling.md) |
| Use it with a repo kept in git | [Git-backed repos](git-repos.md) |
| Get a message in Teams or Slack | [Notifications](notifications.md) |
| Fix a failed run | [Troubleshooting](troubleshooting.md) |

## Requirements

- **Python 3.7 or later.** On a Mac with Munki installed, Munki's own Python works: `/usr/local/munki/munki-python`. Nothing else to install: munki-promote uses only the standard library.
- **Munki's `makecatalogs`,** on the machine that runs munki-promote.
- **Write access to your Munki repo:** mounted (SMB/NFS), local on the Munki server, or a git checkout.
- **macOS or Linux.** CI tests every change on both.

## Download

munki-promote is a single script, [`munkipromote`](https://github.com/joshua-d-miller/munki-promote/blob/main/munkipromote). Clone the [repository](https://github.com/joshua-d-miller/munki-promote) or download the script and [`munkipromotetemplate.json`](https://github.com/joshua-d-miller/munki-promote/blob/main/munkipromotetemplate.json).
