# Receipt printer (100 points)

## Board text

> The counter printer at Schuylkill Pretzel Works spat out something strange
> during Thursday night's rush. Our POS vendor dumped the printer's raw byte
> stream for the whole night: hundreds of order receipts, and one that is not
> an order. Find it and read us what it says.
>
> Bring a laptop; you need a way to read ESC/POS printer data: a small script
> of your own (the format is simple), or any ESC/POS viewer or emulator that
> accepts a raw byte stream. `strings` will not be enough.
> The flag looks like `<prefix>{<text>}`, for example `bsides{...}`, with the
> text printed on that receipt between the braces (lowercase letters, digits
> and underscores).

File given to players: `print.bin` (about 320 KB).

## Hints

1. (cost 15) The file is ESC/POS: `ESC` (0x1b) and `GS` (0x1d) commands mixed
   with printable text. The printer ignores the commands and prints the rest.
2. (cost 25) Receipts end with a paper cut, `GS V`. Render each one and look
   for the receipt that is not an order.

## Walkthrough

1. `strings print.bin` shows ordinary receipt lines, but the pickup tags and
   the ransom text come out as single characters between style commands
   (`ESC E`, `ESC -`, `ESC M`), so no flag text is greppable.
2. Write (or install) a minimal ESC/POS renderer that skips `ESC @/E/-/M/a/t/d`
   (command plus one argument), `GS !` (one argument), `GS v 0` (raster image
   with a length header) and `GS V` (paper cut, splits receipts), and prints
   everything else.
3. About 420 receipts render. Every normal one has a styled `PICKUP TAG`; one
   is headed `YOUR RECIPES ARE OURS`, and its "Proof of access" line is the
   flag. Submit `<prefix>{<text>}`.
