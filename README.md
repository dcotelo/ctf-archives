# CTF archives

Past CTF events, ready to play again or host yourself with
[OWASP CTF in a Box](https://github.com/OWASP/owasp-ctf-in-a-box). Each folder
holds one event: how to run it, the source of its challenges, and a link to its
importable archive.

| Event | Challenges | Tested with | Archive |
|---|---|---|---|
| [BSides Philly 2026](bsides-philly-2026/) | 9 online, plus 4 for a Raspberry Pi table | CTF in a Box v2.1.0 | [Release](https://github.com/dcotelo/ctf-archives/releases/tag/bsides-philly-2026-v1) |

**This repo contains answers.** Flags, solvers and walkthroughs are all here.
To play without spoilers, follow the event's README and stay out of its
`board/` and `pi-hub/` folders.

## How to import an event

You need Docker with Compose v2, `openssl`, and ports 80 and 443 free. This
sets up a kit on your own machine. To host for other people, set up a real box
with the [kit's hosting guide](https://owasp.github.io/owasp-ctf-in-a-box/),
then start at step 3.

1. Download the event's archive (a `.json` file) from its release, linked above.
2. Start OWASP CTF in a Box, in the version the event was tested with:

   ```sh
   git clone -b v2.1.0 https://github.com/OWASP/owasp-ctf-in-a-box
   cd owasp-ctf-in-a-box
   ./scripts/dev-stack up
   ```

   Copy the **admin claim code** it prints. It is shown once.
3. Create an account at <http://localhost/sign-in>, then enter the code at
   <http://localhost/admin/claim>.
4. In **Admin → Event**, turn on **Freeze scoring**. A live event refuses
   imports.
5. Open **Event archive — export / import**, choose the file, click **Import
   bundle**, and confirm twice.

   > **This replaces everything on that box**: challenges, teams, solves and
   > scores. Use a fresh one.
6. Turn **Freeze scoring** off, then click **Launch now**.
7. In your profile, create a team or pick **Play solo**, and start playing.

Each event's README covers what it needs, how to host it, and how to build it
with your own flags. Do that for a competition, because published flags are
public.

## Add your event

Have you run an event with OWASP CTF in a Box? Add it here so others can play
it. An exported archive and a README are enough. See the
[contribution guide](CONTRIBUTING.md), or
[open an issue](https://github.com/dcotelo/ctf-archives/issues) to talk about it
first.

## About

This is a personal project. It is not an official OWASP or BSides release.

## License

Code is [MIT](LICENSE). Challenge text, hints and docs are
[CC BY-SA 4.0](LICENSE-CONTENT).
