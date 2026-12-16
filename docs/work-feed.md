# Work feed format (`work-feed.json`)

WallCal's screen reads a single JSON file, `work-feed.json`, from a **private**
GitHub repository. Something outside WallCal writes that file and pushes it, for example a
scheduled job on a work computer that already has access to your mail and calendar. The Pi
only **reads** it, over SSH, with a read-only deploy key made just for this
(see README › Set it up from your phone › Work feed). The Pi never signs in to Microsoft, Azure, Graph or anything else.

All examples below are fictional.

## Shape

```jsonc
{
  "generated_at": "2026-12-09T09:40:00-05:00",   // when the job wrote this file (ISO-8601 with offset)

  "bids": [
    {
      "project": "Sample Library Renovation",     // required
      "gc": "Acme Builders",                      // general contractor
      "due": "2026-12-11T14:00:00-05:00",         // required, ISO-8601
      "location": "Springfield",                  // optional
      "addenda_count": 2,                         // optional, integer
      "rfi_due": "2026-03-10T12:00:00-05:00",     // optional, RFI deadline
      "status": "Pricing",                        // optional, short text
      "notes": "Alternate 2 required"             // optional
    }
  ],

  "tasks": [
    {
      "title": "Send insurance certificate",      // required
      "list": "Admin",                            // To Do list name (default "Tasks")
      "due": "2026-12-10",                        // optional; date or date-time
      "importance": "high",                       // optional: low | normal | high
      "source": "todo"                            // todo | flagged_email
    }
  ],

  "meetings": [
    {
      "title": "Pre-bid walkthrough",             // required
      "start": "2026-12-09T11:00:00-05:00",       // required
      "end": "2026-12-09T12:00:00-05:00",
      "location": "Job site",                     // optional
      "all_day": false                            // optional; true = shows as "All day"
                                                  // (start/end may then be plain dates)
    }
  ],

  "replies_needed": [
    {
      "from": "Pat Example",                      // required
      "subject": "RFI 12 question",
      "received": "2026-12-09T07:15:00-05:00",    // required
      "project": "Sample Library Renovation"      // optional
    }
  ],

  "addenda": [
    {
      "project": "Sample Library Renovation",     // required
      "number": "3",
      "received": "2026-12-09T08:02:00-05:00",    // required
      "summary": "Revised door schedule"          // optional
    }
  ],

  "quotes": [
    {
      "project": "Example Fire Station",          // required
      "from": "Northwind Electric",
      "received": "2026-12-09T06:30:00-05:00",    // required
      "trade": "Electrical"                       // optional
    }
  ]
}
```

(`jsonc` here only so the example can carry comments. The real file is plain JSON, no comments.)

## Rules

- **Times** are ISO-8601. Include the offset (`-05:00`) or `Z`. Times without an offset
  are treated as local time (America/New_York). A `due` with only a date (`2026-12-10`)
  means "that day": a task becomes overdue the day after.
- **Lenient:** any section can be missing. An item that's missing a required field, or
  has a time that can't be read, is skipped; the rest still show. A file that isn't a
  JSON object keeps the last good data on screen and reports the error on the phone page.
- **Limits:** up to 500 items per section are read; long text is trimmed.

## What the screen does with it

| Section | Work screen |
|---|---|
| `bids` | **Bids due** card, soonest first, with a live countdown ("2 days 4 hrs"). **Red** when due in under 48 hours (or past due), **gold** under 7 days. Past-due bids drop off one day after their due time. |
| `tasks` | **To Do** card, grouped by `list`; `flagged_email` tasks form their own group. Overdue in red first, ★ for `importance: high`. |
| `meetings` | **Today** card, merged with today's events from any iCal calendars set up on the phone page. A meeting in both shows once. |
| `addenda`, `quotes` | **Bid coverage** card: for each open bid, who has quoted it (quotes whose `project` equals the bid's), the latest addendum number and the RFI deadline. |
| `replies_needed` | Not shown on the board (kept for compatibility). |
| `warnings` | Optional list of problems from the exporter's last run (e.g. emails Outlook couldn't read). Not shown on the board; useful for troubleshooting without opening the log on the work computer. |
| `generated_at` | If older than **3 hours** on a weekday between 8 AM and 6 PM (or older than **36 hours** otherwise), the screen shows a small "Feed not updated since …" note. |

The Pi checks the repo every **5 minutes** (paused during night mode) and keeps the last
good copy, so the screen still works offline and after a reboot.
