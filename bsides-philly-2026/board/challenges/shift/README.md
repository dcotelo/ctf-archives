# Shift schedule (100 points)

## Board text

> The Schuylkill Pretzel Works rota for the week of the breach. HR keeps it in
> one spreadsheet, and the accounts-payable clerk was on the clock when her
> login was abused. Whoever built this file left something in it that the
> normal menus will not show you. Find the audit token.
>
> Bring a laptop; you need Excel (with its VBA editor) or `unzip` and a text
> editor. The flag looks like `<prefix>{<words and digits>}`, for example
> `bsides{...}` with the token between the braces.

File given to players: `schedule.xlsx` (a few tens of KB).

## Hints

1. (cost 15) A sheet can be hidden in two ways. Right-click "Unhide" only lists
   one of them; the other is set in the sheet's properties, or in the
   workbook's XML.

## Walkthrough

1. The visible sheets ("Week", "Cover") hold the rota; Thao Nguyen's Thursday
   shift (08:00-17:00) covers 16:42, but nothing there is a flag.
2. Right-click > Unhide is greyed out, or it lists sheets but not `notes`
   (it only ever lists ordinarily hidden sheets). Either:
   - Excel: open the VBA editor (Alt+F11), select the `notes` sheet in the
     Project pane, and set its `Visible` property to `xlSheetVisible` (-1);
     or
   - rename `schedule.xlsx` to `.zip`, unzip it, and open `xl/workbook.xml`:
     one `<sheet>` carries `state="veryHidden"`. Its `r:id` maps through
     `xl/_rels/workbook.xml.rels` to `xl/worksheets/sheet3.xml`, whose cell
     value is a string in `xl/sharedStrings.xml`.
3. Sheet `notes` reads "audit token" with the flag beside it. Submit it as is.
