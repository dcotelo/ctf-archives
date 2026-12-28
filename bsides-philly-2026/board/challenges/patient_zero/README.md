# Patient zero (200 points, chain step 1)

## Board text

> Schuylkill Pretzel Works has been breached, and every investigation starts
> with one question: how did they get in? Somebody in accounts payable opened a
> phishing email, and the mail gateway and the web proxy both kept their logs.
> Our mail archive holds two dozen lure emails that all look equally believable.
> Only one of them was delivered to a person who then clicked it.
>
> Find that email and give us three facts, joined by underscores:
> the user who was the victim, the first label of the payload domain in the
> email's link, and the first label of the relay host that handed the message
> to our gateway.
>
> Bring a laptop; you need `grep` and a text editor or email client that can
> open `.eml` files. The flag looks like `<prefix>{victim_payloaddomainlabel_relayhost}`,
> for example `bsides{...}`. The victim is a login name such as `jdoe`, the
> payload domain label is the part before the first dot of
> `label.example-site.example`, and the relay host is the first label of the
> relay's name on the outer `Received:` line, such as `relay01` in
> `relay01.sender.example`. All three are lowercase letters and digits.

File given to players: `phish.zip` (24 `.eml` files under `mail/`, `maillog`, `proxy.log`; about 270 KB compressed, about 2.3 MB unpacked).

## Hints

1. (cost 30) Every lure has a `Message-ID`. The mail log shows which ones were
   delivered; the proxy log shows which links were clicked. Only one qualifies.
2. (cost 40) The recipient is stripped from the emails, so the victim comes
   from the logs, not the `.eml`. The relay is in the topmost `Received:`.

## Walkthrough

1. `unzip phish.zip`. List the Message-IDs: `grep -h '^Message-ID' mail/*.eml`.
2. The proxy log marks lure clicks with `?m=<id>` (the part of the Message-ID
   before the `@`) on `newly-registered` domains:
   `grep 'm=' proxy.log | grep newly-registered`. Six decoys were clicked from
   mail that bounced; only one clicked message was actually delivered.
3. For each candidate, `grep '<message-id>' maillog` gives the queue id, then
   `grep <queue-id> maillog` shows `status=sent` (delivered), `bounced` or
   `deferred`. Exactly one email is delivered and clicked.
4. The `to=<...>` of that delivery and the `user=` of the click are the same
   login: the victim (`tnguyen`).
5. In that `.eml`, the link `https://<label>.<domain>/open?m=...` gives the
   payload domain label, and the first `Received:` line (top of the headers)
   names the relay host: its first label is the third token.
6. Submit `<prefix>{<victim>_<label>_<relay>}`.

### Organizers: choosing the real label and relay

`FLAG_PATIENT_ZERO` is `<prefix>{tnguyen_<label>_<relay>}`. The real tokens
must look like the 24 decoys, or the real email stands out: `<label>` is one
lowercase word, letters only (the decoys are `docsview`, `invoiceportal`,
`filedrop`, ...), and `<relay>` is a lowercase word followed by a number from
1 to 19 (the decoys are `mta4`, `gw12`, `outbound7`, ...). Pick words that
are not in the decoy lists in `gen.py` (the generator drops a clashing decoy,
but a unique real token is better). The board text uses `relay01` as its
example because no decoy can be spelled that way.
