# Contributing

Thank you for helping keep past CTFs playable. You can add an event you ran, or
fix one that is already here. Not sure about something?
[Open an issue](https://github.com/dcotelo/ctf-archives/issues) before you do
the work. Please don't post flags or solutions in issue titles.

## Add your event

Any event that ran on
[OWASP CTF in a Box](https://github.com/OWASP/owasp-ctf-in-a-box) is welcome,
large or small. An exported archive and a README are enough. Generators,
solvers and walkthroughs are a bonus.

### 1. Check that you can share it

- **You have the right to publish it.** Everyone who wrote a challenge agrees
  to the licenses here: MIT for code, CC BY-SA 4.0 for everything else.
- **The event is over**, and you won't use these flags again. They become
  public for good.
- **Nothing in it is reused.** If a flag, password or key is used anywhere
  else, change it there before you publish.

### 2. Export the archive

In your box, go to **Admin → Event**, open **Event archive — export / import**
and export the event. The kit leaves out contestant progress, but it includes
every flag, the challenge files and the event's settings.

### 3. Remove private data

Open the exported file, the challenge files and your README, and look for:

- names, handles, emails or photos of players and staff
- real passwords, API keys, tokens, private keys or webhook addresses
- internal hostnames, IP addresses and links that only worked at your event
- location data in photos
- anything from a real company or person that you may not publish

Check your git history too. Deleting a file in a later commit does not remove
it from the branch.

### 4. Test it

Import the archive into a fresh kit by following the
[import steps](README.md#how-to-import-an-event). Then, as a player:

- download every file
- submit every flag
- confirm that locked steps open in the right order

Challenges that need a server or hardware can't be solved from the archive
alone. Say so in the README, and include what is needed to run them if you can.

### 5. Open a pull request

Add one folder, named after the event and year, such as `my-event-2026/`:

- **`README.md`** (required): what the event was, the list of challenges with
  their categories and points, the tools players need, the kit version you
  tested with, and a clear spoiler warning. The
  [BSides Philly README](bsides-philly-2026/README.md) is a good model.
- **Sources** (optional): generators, solvers, walkthroughs, print material.

Then add a row for it to the table in the main [README](README.md).

**Do not commit the archive file.** Link to it in the pull request, for example
from a release on your fork. After review, a maintainer attaches it to a release
here with its SHA-256 checksum.

Challenges must be safe to download and run. Programs that imitate malware must
be harmless, and the README must say what they do.

## Fix an event

Bug fixes, clearer instructions and reports of broken challenges are welcome.
From the event's folder, run:

```sh
make archive   # build every file and run every solver
make test      # run every test
```

If your change alters a challenge file, its text or its hints, say so in the
pull request. It will need a new release. If you use an AI coding agent, point
it at [AGENTS.md](AGENTS.md).

## Report a security problem

If you find private data or a real credential in this repo, don't open a public
issue. [Report it privately](https://github.com/dcotelo/ctf-archives/security/advisories/new)
instead; only the maintainers can see the report. The flags and logins in
`*.2026.env` files are public on purpose.
