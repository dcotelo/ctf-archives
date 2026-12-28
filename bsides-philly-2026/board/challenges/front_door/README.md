# Front door (100 points)

## Board text

> Schuylkill Pretzel Works noticed something wrong on Thursday afternoon:
> the accounts-payable clerk's login was used from somewhere it should not
> have been. The VPN gateway keeps a full day of authentication logs. Somebody
> hammered the front door until it opened. Find the one login that let them in
> and give us the session id it was handed.
>
> Bring a laptop; you need `grep` or `zgrep` (or any tool that reads gzip).
> The flag looks like `<prefix>{<session id>}`, for example
> `bsides{...}` with the session id from the log between the braces.

File given to players: `auth.log.gz` (about 205,000 lines, about 4 MB compressed).

## Hints

1. (cost 20) Attackers who guess passwords fail a lot before they succeed. Look
   for a source address whose run of failures ends in a success; the
   noisiest address is not always the one that got in.

## Walkthrough

1. `zcat auth.log.gz | grep Failed | grep -o 'from [0-9.]*' | sort | uniq -c | sort -rn | head`
   shows two addresses with huge failure counts. 203.0.113.99 only ever fails.
2. `zgrep Accepted auth.log.gz | grep 203.0.113.66` returns exactly one line:
   the password for `tnguyen` was accepted right after about 950 failures
   across many usernames, a few minutes after 16:42 ET on Dec 10.
3. The `session=` value at the end of that line is the flag body. Every other
   line carries a same-shaped `session=` decoy, so it must be the right line.
   Submit `<prefix>{<session id>}`.
