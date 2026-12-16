# Get started

This sets up munki-promote on the machine that has your Munki repo (an admin Mac with the repo mounted, or the Munki server), runs a dry run, then the real thing.

## 1. Get the script

```bash
git clone https://github.com/joshua-d-miller/munki-promote.git
cd munki-promote
```

The script is `munkipromote`. It only needs Python 3.7 or later. On a Mac with Munki installed you can run it with Munki's Python: `/usr/local/munki/munki-python munkipromote`.

## 2. Write the config

Copy the template and edit it:

```bash
cp munkipromotetemplate.json munkipromote.json
```

```json
{
  "main": {
    "REPO": "/Volumes/munki/repo",
    "MAKECATALOGS": null,
    "TEAMS_WEBHOOK": "",
    "SLACK_WEBHOOK": ""
  },
  "promotions": [
    {
      "TITLE": "Ring 1",
      "APPS": ["Firefox", "GoogleChrome"],
      "TIME": 2,
      "PROMOTE_FROM": "testing",
      "PROMOTE_TO": "ring1"
    },
    {
      "TITLE": "Production",
      "APPS": ["Firefox", "GoogleChrome"],
      "TIME": 5,
      "PROMOTE_FROM": "ring1",
      "PROMOTE_TO": "production"
    }
  ]
}
```

- `REPO` is your Munki repo, the folder that holds `pkgsinfo` and `catalogs`.
- `APPS` are Munki item **names**, the `name` key in each pkginfo, not display names.
- `TIME` is the number of days an item must go unchanged in `PROMOTE_FROM` before it moves.

Every key is described in [Configuration](configuration.md).

## 3. Dry run

```bash
./munkipromote --dry-run
```

It reads `munkipromote.json` next to the script, lists what each group *would* promote and changes nothing. Check that the right items appear. If an item you expect is missing, see [Troubleshooting](troubleshooting.md#an-item-isnt-promoted).

## 4. Run it

```bash
./munkipromote
```

It moves the items, runs `makecatalogs` and prints what moved. On the next run each promoted item waits its full `TIME` in its new catalog before it moves again.

## 5. Run it every day

Promotion only happens when munki-promote runs, so schedule it: with cron or launchd, or better, from CI where you get logs, history and notifications for free. See [Scheduling and CI](scheduling.md).
