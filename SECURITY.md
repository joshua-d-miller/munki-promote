# Security policy

munkipromote edits the catalogs of a Munki repo, which decides what software
reaches managed Macs, so security reports matter.

## Reporting a vulnerability

**Please don't open a public issue.** Report it privately through GitHub:
**Security → Report a vulnerability** on this repository
(<https://github.com/joshua-d-miller/munki-promote/security/advisories/new>).

Include what you found, the commit you're running, your OS and Python
version, and steps to reproduce. Never include real webhook URLs or anything
else from your Munki repo you wouldn't publish.

You'll get an acknowledgement within a few days. Fixes go to the `main`
branch and are credited in the commit or release notes unless you'd rather
not be named.

## Supported versions

Only the latest code on `main` is supported.

## What counts

Anything that could put software in a catalog it shouldn't be in (early,
skipping a ring, or chosen by someone without write access to the repo), leak
a Teams or Slack webhook URL, corrupt pkginfo files, or make the CI examples
expose secrets or the repo. Weaknesses in a deployment's own web server, file
share or CI permissions are out of scope, but advice on safe defaults is
welcome.
