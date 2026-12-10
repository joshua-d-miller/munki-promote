Munki Promote
=========

This Python script will allow the user to set it up to automatically (with Jenkins or a launch daemon) check their Munki Repository and change the catalog based off the last modified time.  As of the latest update, multiple catalogs can be defined.  Each section is treated as a catalog and you define what you want to promote and from what catalog.  The munki team has indicated that this will most likely never be incorporated but you can use this script at your own discretion.

Requirements
------------

**munki** - Obviously

**Python 3.7+** - The script runs with `python3` on your `PATH`. On a Mac with Munki installed you can use Munki's bundled Python instead: `/usr/local/munki/munki-python munkipromote`

**Your Repo accessible via SMB mount or other means**

Setup
-----

Copy the munkipromotetemplate.json as munkipromote.json and configure the variables:
```
{
  "main": {
    "REPO" : "/Volumes/munki/repo", <-- Your Munki Repo Location Here
    "MAKECATALOGS" : null, <-- Your makecatalogs location if not /usr/local/munki/makecatalogs
    "TEAMS_WEBHOOK": "" <-- Enter your incoming WebHook here if you'd like the output to be sent to Teams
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

For each promotion group, any pkginfo in `PROMOTE_FROM` whose file has not been modified for `TIME` days has its catalogs set to `PROMOTE_TO`. If anything was promoted, `makecatalogs` runs afterwards. Groups with missing keys are skipped with a message.

Because age is the pkginfo file's modification time, copying the repo (rsync, git checkout) resets the clock for every item.

Testing
-------

```
python3 test_munkipromote.py
```

Jenkins Config
--------------

What you can do is configure this to automatically work with Jenkins.  This file is now an executable so you can actually just export the path of where you synced the repository (ex. /Users/macadmin/Documents/munki-promote) by using this command:

**export PATH=$PATH:/Users/macadmin/Documents/munki-promote**

Put this at the beginning of your job script and you won't have to worry about adding it permanently.

Notes
-----

Please keep in mind that this is a proof of concept and may not work in your environment. Feel free to contact me on [MacAdmins Slack](https://macadmins.org)
