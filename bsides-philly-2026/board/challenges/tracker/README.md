# Delivery tracker (200 points)

## Board text

> The delivery vans at Schuylkill Pretzel Works are dispatched from a small
> tracker repository: route manifests, gateway settings, the lot. Someone
> pasted a live gateway key into it, and the team rotated keys again and
> again to cover their tracks. A year of cleanup later, the one key that was
> actually live is still somewhere in that repository, but nobody can point
> to it from the history anyone looks at. Recover the flag from the commit
> that recorded the real rotation.
>
> Bring a laptop; you need `git` (the real command-line tool, version 2.x).
> The flag looks like `<prefix>{<body>}`, for example `bsides{...}`.

File given to players: `tracker.tar.gz` (about 2 MB; a git working directory
with its `.git`). `src/keys.py` inside it tells you what a real key looks like.

## Hints

1. (cost 30) Look for commits that no branch can reach. `git fsck` can list
   them, but you have to tell it not to trust the reflog.
2. (cost 50) Many keys in the history look right and are not. The repository's
   own `src/keys.py` says which one is real: the last two hex digits are a
   checksum of the rest.

## Walkthrough

1. `tar xzf tracker.tar.gz && cd tracker` (optionally `git reset` to rebuild
   the index; it is not needed).
2. `git log -p | grep -o 'spw_live_[0-9a-f]*'` finds about 40 keys; none of
   them validates with `is_valid_key()` in `src/keys.py` (CRC-8, polynomial
   0x07, of the first 30 hex digits equals the last two).
3. `git fsck --unreachable --no-reflogs` lists a handful of unreachable
   commits. `git cat-file -p <sha>` on each shows
   `rotate leaked key <key>; flag <flag>`.
4. Only one of those keys validates. Its message carries the flag; submit it.
