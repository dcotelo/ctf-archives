# The leak (300 points, chain step 2)

## Board text

> Thursday evening, the same day the phish was clicked, the
> accounts-payable workstation at Schuylkill Pretzel Works started talking to
> the internet in a very strange way. Our DNS resolver kept a packet capture of
> every query on the office network from 19:30 to 20:45 ET. We think the
> customer list walked out the door one lookup at a time. Work out what left,
> put it back together, and find the flag inside it.
>
> The capture is in `leak.zip`. To open it, use `unzip` or 7-Zip; the password is your previous flag
> (the full Patient zero flag, prefix and braces included). Inside is a
> `.pcapng` file.
>
> Bring a laptop with Wireshark or `tshark`, plus something that can do base32
> and XOR (CyberChef or a few lines of Python). The intruder's tooling came
> from the same payload you traced in Patient zero.
> The flag looks like `<prefix>{...}`, for example `bsides{...}`.

File given to players: `leak.zip` (ZipCrypto, one member `leak.pcapng`;
about 310 KB zipped, about 1.3 MB and 8,000 DNS packets unpacked).

## Hints

1. (cost 45) Show only queries (`dns.flags.response == 0`) and look for a zone
   whose first labels are long and random. The DNS transaction ID counts up;
   some queries were sent twice.
2. (cost 75) Two zones look like exfiltration and only one decodes. The labels
   are base32; the bytes underneath are XORed with the payload domain label,
   the middle token of your Patient zero flag.

## Walkthrough

1. `unzip -P '<your Patient zero flag>' leak.zip` (quote it: the braces are
   shell characters), or 7-Zip with the same password.
2. Find the noisy zones:
   `tshark -r leak.pcapng -Y 'dns.flags.response == 0' -T fields -e dns.qry.name | cut -d. -f2- | sort | uniq -c | sort -rn | head`.
   Two zones carry long base32 labels from `10.20.3.41` (the victim):
   `cdn-sync.badpretzel.example` and `t.qsr-telemetry.example`. Their
   transaction IDs overlap, so they must be pulled apart by zone.
3. Pull one zone with its sequence numbers:
   `tshark -r leak.pcapng -Y 'dns.flags.response == 0 && dns.qry.name contains "badpretzel"' -T fields -e dns.id -e dns.qry.name`.
   The queries arrive out of order and about one in seven is a retransmit with
   the same ID and name.
4. Keep the first label of each query, drop duplicate IDs, sort by ID and
   concatenate: `... | sort -u | sort -k1,1 | cut -f2 | cut -d. -f1 | tr -d '\n'`
   (the IDs are fixed-width hex, so a text sort is a numeric sort).
5. Upper-case the string, pad it with `=` to a multiple of 8, base32-decode it,
   and XOR the bytes with the middle token of the Patient zero flag (the
   payload domain label, repeated). CyberChef: To Upper case (All), From Base32, XOR (key as UTF8).
   The result is `customers.csv`; the telemetry zone decodes to noise.
6. One customer row's `notes` column reads `promo override <prefix>{...}`.
   Submit that flag.
