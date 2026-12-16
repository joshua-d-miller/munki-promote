# Scheduling and CI

munki-promote only promotes when it runs, so run it on a schedule, once a day is typical, on a machine that can write to your Munki repo. CI is the best place: you get a log of every run, a history, a red job when something fails, and a safe place for webhook URLs.

Whichever you choose, run only **one** schedule per repo, and start with `--dry-run` until the output looks right.

## CI

Run the job on an agent or self-hosted runner that has the Munki repo locally or mounted, for example the Munki server itself. Keep `munkipromote` and your `munkipromote.json` in a git repository the job checks out. Each example below runs on weekday mornings, can be started by hand as a dry run, and never runs twice at once. Edit the repo path and the runner label to match your setup.

=== "Jenkins"

    ```groovy
    --8<-- "examples/Jenkinsfile"
    ```

=== "GitHub Actions"

    ```yaml
    --8<-- "examples/github-actions.yml"
    ```

=== "GitLab CI"

    ```yaml
    --8<-- "examples/gitlab-ci.yml"
    ```

If your Munki repo itself is stored in git, use the example on [Git-backed repos](git-repos.md) instead: it commits and pushes the promotions.

## cron (Linux)

Add a line to root's crontab (`sudo crontab -e`), for 06:00 on weekdays:

```text
0 6 * * 1-5  /usr/bin/python3 /opt/munki-promote/munkipromote --config /opt/munki-promote/munkipromote.json >> /var/log/munkipromote.log 2>&1
```

## launchd (macOS)

Save this as `/Library/LaunchDaemons/com.joshua-d-miller.munkipromote.plist`, owned by `root:wheel` with mode `644`, for 06:00 every day:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.joshua-d-miller.munkipromote</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/munki/munki-python</string>
        <string>/usr/local/munki-promote/munkipromote</string>
        <string>--config</string>
        <string>/usr/local/munki-promote/munkipromote.json</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>6</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/var/log/munkipromote.log</string>
    <key>StandardErrorPath</key>
    <string>/var/log/munkipromote.log</string>
</dict>
</plist>
```

Then load it:

```bash
sudo launchctl bootstrap system /Library/LaunchDaemons/com.joshua-d-miller.munkipromote.plist
```

The repo must be mounted at 06:00. If it's a share that isn't always mounted, CI on the Munki server is the simpler choice.

!!! warning "Webhook URLs on a Mac or Linux box"
    Without CI there's no secret store. Put the webhook URL in `munkipromote.json` and make the file readable by root only (`sudo chmod 600 munkipromote.json`). Don't put it in the LaunchDaemon plist or the crontab line: other users on the machine can read those.
