# The work computer job (Windows + classic Outlook)

This is the job that **writes** `work-feed.json` and pushes it to your private feed repo. It runs
on your **work computer**, every 15 minutes while you're signed in. The Pi only reads the result.

It uses the Outlook and Excel already on that computer. It does **not** use Microsoft Graph or
Azure, asks for no Microsoft password, and sends nothing anywhere except your private feed repo.

> **Check your company's rules first.** This copies bid names, GCs, meeting titles, task titles
> and email subjects/senders into a private GitHub repo. Make sure that's allowed where you work.
> Keep the feed repo **private**.

## What it reads

| Board card | Where it comes from |
|---|---|
| **Bids due** | Your bid spreadsheet (`.xlsx`, `.xlsm`, `.xls` or `.csv`). If `bids_file` is blank, it reads `bids.csv` from the feed repo folder instead (pulled before each export, so it can be kept up to date from anywhere). Needs a header row with **Project** and **Due** (or **Bid Date**). Uses **GC**, **Time**, **Location**, **Addenda**, **Status**, **Notes**, **RFI Due** and **Match** if present. **Match** holds extra phrases (separated by `;`) that identify the bid in email, e.g. `Sample Library;Media Ctr`. Rows whose Status is Submitted, Won, Lost, No Bid, Declined, Awarded or Cancelled are left out. If the due date has no time, it uses **2:00 PM** (`default_due_time`). |
| **To Do** | Outlook **Tasks** and their subfolders (your Microsoft To Do lists), unfinished only; plus **flagged emails** in the Inbox and its subfolders. |
| **Today** | Today's Outlook calendar. Cancelled meetings are skipped; private ones show as "Private appointment". |
| **Replies needed** | Inbox emails from the last 7 days that you were sent directly, haven't replied to or forwarded, and that ask a question (a `?` in the subject or the new part of the message). To force one onto the board, give it the Outlook category **Reply**. To use only the category, set `reply_auto` to `false`. |
| **Addenda** (Bid coverage card) | Inbox emails from the last 45 days (`bid_mail_days_back`) with "addendum" or "addenda" in the subject that name a bid on the list (its project name or a Match phrase). The latest addendum number shows per bid. |
| **Quotes** (Bid coverage card) | Inbox emails from the last 45 days from a person (not a bidding portal) that name a bid on the list and say quote, proposal or pricing in the subject or the start of the email. Invites, reminders and RFI notices are skipped, except a supplier's reply to your own invitation to bid (subject `RE: Invitation to Bid from ...`, set by `own_invite_pattern`) that has a PDF, Excel or Word file attached. A quote a coworker forwards to you is credited to the supplier on the forwarded `From:` line. Each sender counts once per bid. |

## Setup (about 10 minutes)

You need: classic Outlook (not "New Outlook"), **Git for Windows** (https://git-scm.com/download/win,
default options), and the private feed repo on GitHub with a README in it.

1. Open **PowerShell** (Start menu, type *PowerShell*) and paste these one at a time:

   ```powershell
   cd $env:USERPROFILE\Downloads
   ```
   ```powershell
   Invoke-WebRequest -UseBasicParsing https://raw.githubusercontent.com/fjlax99/wallcal/main/exporter/windows/Setup-WorkFeed.ps1 -OutFile Setup-WorkFeed.ps1
   ```
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\Setup-WorkFeed.ps1
   ```

2. Follow the prompts. Setup will:
   - make a key for this computer and show it (already copied). On GitHub, open the **feed repo**
     › **Settings** › **Deploy keys** › **Add deploy key**, title `Work computer (push)`, paste it,
     and **tick "Allow write access"**. (This is a different key from the Pi's, which stays
     read-only.) Never add it to the public `wallcal` repo.
   - ask for the feed repo's SSH address (`git@github.com:YOURNAME/wallcal-feed.git`);
   - ask for the bid spreadsheet's path (Shift + right-click it › **Copy as path**), or press Enter to use `bids.csv` in the feed repo;
   - do a test run and show you the file before anything is sent;
   - push it and create the **WallCal work feed** scheduled task (every 15 minutes).

The board shows the new data within about 5 minutes.

## Day to day

- **Log:** `%LOCALAPPDATA%\WallCalFeed\export.log` (one line per run).
- **Settings:** `%LOCALAPPDATA%\WallCalFeed\feed-config.json`. Edit with Notepad: column names,
  statuses to skip, patterns for addenda/quotes, which cards to include, how many items. Run setup
  again to change the spreadsheet or repo.
- **Run it now:** in Task Scheduler, right-click **WallCal work feed** › **Run**. Or test without
  sending: `powershell -ExecutionPolicy Bypass -File $env:LOCALAPPDATA\WallCalFeed\Export-WorkFeed.ps1 -NoPush`
- **Stop it:** `Unregister-ScheduledTask -TaskName 'WallCal work feed'`, then delete the deploy key
  on GitHub.
- The board says **"Feed not updated since …"** when the computer is off or signed out for a while
  (more than 3 hours on a weekday 8 AM–6 PM, otherwise 36 hours). That's expected overnight and on
  weekends if the computer sleeps.

## Troubleshooting

| In the log | What to do |
|---|---|
| `Couldn't open classic Outlook` / `Outlook.Application` errors | Use classic Outlook, and don't run Outlook as administrator. |
| A pop-up "A program is trying to access e-mail address information" | Outlook's security check, shown when antivirus looks out of date. Ask IT, or set `include_replies` to `false`. |
| `Bids: need a Project and a Due column` | The log lists the columns it found. Add your names to `bids_columns` in the settings. |
| `git push ... denied` / `Permission denied (publickey)` | The work computer's key isn't on the feed repo, or "Allow write access" isn't ticked. |
| Nothing in the log at all | The scheduled task isn't running. Check Task Scheduler; some company PCs block scripts (ask IT). |
