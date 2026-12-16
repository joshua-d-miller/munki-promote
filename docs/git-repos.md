# Git-backed repos

If your Munki repo is a git repository, munki-promote measures an item's age from git instead of from the file: a clone or checkout gives every file a new modification time, which would make every item look brand new.

## How ages work in git

- **An item's age is the date of the last commit that changed its pkginfo.** Importing an item, editing it or promoting it are all commits, so each restarts its clock.
- **Uncommitted changes and untracked files use the file's modification time.** So a promotion that hasn't been committed yet (in a live clone on the server, for example) still counts as "just changed", and the item can't skip a ring's wait.
- **The full history is needed.** In a shallow clone every file looks as old as the one commit that was fetched, so munki-promote refuses to run on one and says so. In GitHub Actions, check out with `fetch-depth: 0`.

munki-promote notices git by itself; there's nothing to configure.

## Keep the script out of the served folder

Munki clients fetch the repo over HTTP, so anything inside the served folder can be downloaded, including `munkipromote.json` and your whole `.git` history. Keep the Munki repo in a subfolder and serve only that:

```text
.github/workflows/munkipromote.yml
munkipromote/munkipromote
munkipromote/munkipromote.json
repo/                      <- the Munki repo, the only folder served
  catalogs/ manifests/ pkgs/ pkgsinfo/ ...
```

If you can't change the layout, deny those paths in your web server, or leave them out of your sync to the server.

## Promote from CI and push

This GitHub Actions workflow uses that layout. It checks out the full history, promotes, then commits and pushes the changed `repo/pkgsinfo` and `repo/catalogs`. Your server then picks the change up the way it already does (pull, sync or deploy).

```yaml
--8<-- "examples/github-actions-git-repo.yml"
```

## "Dubious ownership"

If the job runs as a different user from the one that owns the clone, git refuses to read it. munki-promote then warns and falls back to file times, which are wrong in a fresh clone. Allow the folder for the CI user:

```bash
git config --global --add safe.directory /path/to/repo
```
