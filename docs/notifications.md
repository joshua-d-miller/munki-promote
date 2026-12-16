# Notifications

After each run (but not a dry run), munki-promote can post a summary to Microsoft Teams, Slack, or both: what moved in each group, and any problems.

```text
Munki-Promote Run - December 16, 2026 06:00 AM
The following items defined in Ring 1 were promoted to the ring1 catalog from the testing catalog...
• Firefox - 120.0
• GoogleChrome - 119.0
No items defined in Production were promoted to the production catalog from the ring1 catalog...
Problems (see the job log):
• makecatalogs failed, so the catalogs are out of date
```

## Teams

1. In the channel, open **Workflows** and choose the template **Post to a channel when a webhook request is received**.
2. Copy the URL it gives you.
3. Set it as `MUNKIPROMOTE_TEAMS_WEBHOOK` in your CI's secrets, or as `TEAMS_WEBHOOK` in the config.

The message is an Adaptive Card. URLs from the older Office 365 Connectors accept it too.

## Slack

1. Create a Slack app in your workspace and turn on **Incoming Webhooks**.
2. Add a webhook for the channel and copy its URL.
3. Set it as `MUNKIPROMOTE_SLACK_WEBHOOK` in your CI's secrets, or as `SLACK_WEBHOOK` in the config.

## Keep webhook URLs secret

Anyone with a webhook URL can post to your channel. Keep it in your CI's secret store (the examples on [Scheduling and CI](scheduling.md) read it from there), or in a config file only root can read. Never put it in a config inside the Munki repo, where clients can download it.

## When a message can't be sent

The run exits with `1` and the log shows the service's reply, for example `HTTP Error 400: Bad Request no_text`. Teams sometimes reports a problem, such as too many messages, inside a normal reply; munki-promote counts that as a failure too.
