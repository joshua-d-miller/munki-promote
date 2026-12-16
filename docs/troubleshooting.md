# Troubleshooting

## Start here

```bash
munkipromote --config munkipromote.json --repo /path/to/repo --dry-run
```

A dry run shows what each group would promote and every problem with the config, without changing anything. Include its output (with webhook URLs removed) when you ask for help or [open an issue](https://github.com/joshua-d-miller/munki-promote/issues).

## Common problems

**"… pkgsinfo does not exist. Is the repo mounted?"**
:   `REPO` or `--repo` doesn't point at a Munki repo, or the share isn't mounted. Point it at the folder that holds `pkgsinfo`.

**"Could not read munkipromote.json: …"**
:   The file is missing or isn't valid JSON, or it has no `promotions` list or `REPO`. The message says which. Without `--config`, munki-promote looks for `munkipromote.json` next to the script.

**"Skipping promotion group 'X': missing PROMOTE_TO"** (or `TIME must be a number of days`)
:   That group is incomplete; the others still run and the run exits with `1`. Every group needs `TITLE`, `APPS`, `TIME`, `PROMOTE_FROM` and `PROMOTE_TO`. See [Configuration](configuration.md#promotions).

**"… is a shallow git clone, so commit dates are wrong."**
:   The Munki repo is a git clone without its full history. Clone it fully; in GitHub Actions use `fetch-depth: 0`. See [Git-backed repos](git-repos.md).

**"Warning: git could not read …, using file times"**
:   Usually "dubious ownership": the job runs as another user than the clone's owner. See [Git-backed repos](git-repos.md#dubious-ownership).

**"Could not send Teams notification: …"** or Slack
:   The webhook URL is wrong or was removed, or the service refused the message; its reply follows the message. See [Notifications](notifications.md#when-a-message-cant-be-sent).

### An item isn't promoted

Check, in order:

1. **The name.** `APPS` lists the pkginfo `name` key (`GoogleChrome`), not the display name (`Google Chrome`).
2. **The catalog.** The pkginfo's `catalogs` must include `PROMOTE_FROM`.
3. **Its age.** It must be unchanged for `TIME` days. Any edit restarts the clock, and so does copying the repo. In git, it's the last commit that changed the file.
4. **One step per run.** An item promoted by one group waits for the next run before another group can move it.

## makecatalogs

**"Could not update the Munki catalogs. Please run makecatalogs."**
:   The pkginfo files were changed but the catalogs weren't rebuilt, so Macs don't see the promotions yet. The reason follows the message. munki-promote runs `makecatalogs` on every run, so once the cause is fixed the next run catches up; or run `makecatalogs` by hand.

### makecatalogs on Linux

Munki's `makecatalogs` starts with `#!/usr/local/munki/munki-python`, which only exists where Munki is installed. munki-promote says so when it's the problem. Point `MAKECATALOGS` at a small wrapper that runs it with a Python you have:

```bash
#!/bin/sh
exec python3 /opt/munki/code/client/makecatalogs "$@"
```

`makecatalogs` also refuses files in `pkgsinfo` that aren't pkginfo plists. munki-promote skips those, but `makecatalogs` fails on them, so keep notes and other files out of `pkgsinfo`.
