# WallCal: a family wall calendar for Raspberry Pi

A Skylight-style calendar display for a Raspberry Pi and a regular monitor. It runs as a
full-screen app (not a web page) and starts by itself when the Pi powers on. It shows:

- **Today**: today's events with times, all-day events first
- **Coming up**: the next week, day by day
- **Month calendar**: colored dots on days with events, today highlighted
- **Shopping list**: from Todoist (add items by voice with Alexa)
- **Family photos**: a slideshow of photos you upload from your phone
- **Weather**: temperature, conditions, high/low and chance of rain
- **Countdowns**: "5 days until Mom's birthday"

You set it up and add photos from your phone. There's no keyboard or mouse on the wall.

![Landscape layout](docs/screen-landscape.png)

It also has a **Work mode** for an office wall: bids due with live countdowns, To Do tasks,
today's meetings, and emails waiting for a reply ([section 10](#10-work-mode)). It updates
itself automatically ([section 11](#11-automatic-updates)).

---

## Contents

1. [Parts list](#1-parts-list)
2. [Prepare the memory card](#2-prepare-the-memory-card)
3. [Connect the hardware](#3-connect-the-hardware)
4. [Install the calendar](#4-install-the-calendar)
5. [Set it up from your phone](#5-set-it-up-from-your-phone)
6. [Adding photos](#6-adding-photos)
7. [Countdowns](#7-countdowns)
8. [Adding shopping items with Alexa](#8-adding-shopping-items-with-alexa)
9. [Night mode](#9-night-mode)
10. [Work mode](#10-work-mode)
11. [Automatic updates](#11-automatic-updates)
12. [Troubleshooting](#12-troubleshooting)
13. [Good to know](#13-good-to-know)
14. [For tinkerers](#14-for-tinkerers)

---

## 1. Parts list

Rough US prices, late 2026.

| Part | What to buy | Approx. |
|---|---|---|
| Computer | **Raspberry Pi 4 Model B**, any memory size (2 GB or more; 3 GB is plenty) | $45–60 |
| Power supply | **Official Raspberry Pi 15 W USB-C power supply** (5.1 V / 3 A). Off-brand phone chargers often cause problems. | $8–12 |
| Memory card | **SanDisk Extreme 64 GB microSD (A2)**, or Samsung EVO Plus 64 GB | $10–13 |
| Case | Official Raspberry Pi 4 case, or the Flirc Pi 4 case (silent, no fan) | $6–16 |
| Video cable | **Micro-HDMI (male) to full-size HDMI (male)**, 3–6 ft (e.g. UGREEN, Amazon Basics) | $8–10 |
| Monitor | **Acer SA243Y** (23.8", 1920×1080), using its own power adapter | (have it) |
| For setup only | A computer on the same Wi-Fi, or a USB keyboard for one-time use | — |

The Acer stands **wide (landscape)** on its own stand, which is the layout shown above. If
you'd rather hang it tall (portrait), the app has a portrait layout too (see
[Screen](#screen-and-night-mode)). You'd then need a wall mount or stand that holds the
monitor in portrait.

---

## 2. Prepare the memory card

You'll do this on a regular computer (Windows or Mac) with a microSD card reader.

1. Download and install **Raspberry Pi Imager** from <https://www.raspberrypi.com/software/>.
2. Put the microSD card in your computer and open Raspberry Pi Imager.
3. **Device:** choose **Raspberry Pi 4**.
4. **Operating system:** choose **Raspberry Pi OS (64-bit)**. This is the normal desktop
   version, usually the first in the list. Don't pick "Lite".
5. **Storage:** choose your microSD card. Double-check it's the card and not another drive.
6. When Imager offers **customisation** (it may say *Edit settings* or show customisation
   steps), fill in the following:
   - **Hostname:** `wallcal`
   - **Username and password:** pick a username (for example `family`) and a password.
     **Write them down**; you'll need them once in step 4.
   - **Wi-Fi:** your home Wi-Fi name (SSID) and password, and **Wi-Fi country: US**.
   - **Locale / time zone:** `America/New_York`, keyboard layout `us`.
   - **Remote access / Services:** turn on **Enable SSH** and choose **Use password authentication**.
7. Save, confirm, and let it write. This takes 5–15 minutes. When it says it's finished,
   take the card out.

---

## 3. Connect the hardware

1. Put the Pi in its case and slide the microSD card into the slot on the underside of the Pi.
2. Plug the **small end** of the video cable into the Pi's micro-HDMI port marked **HDMI0**.
   It's the one **next to the USB-C power port**.
3. Plug the **big end** into the **HDMI** port on the back of the Acer monitor.
4. Plug in the monitor's power adapter and turn the monitor on.
5. Plug the Pi's power supply into the Pi's USB-C port. The Pi turns on by itself; it has no power button.

The first start takes a couple of minutes, and the Pi may restart once on its own. You'll see
the Raspberry Pi desktop (a picture with a taskbar). That's expected until step 4.

---

## 4. Install the calendar

You need to type **one command** on the Pi. Pick **A** (from your computer, no keyboard on the Pi)
or **B** (plug a keyboard into the Pi once).

The command:

```bash
curl -fsSL https://raw.githubusercontent.com/fjlax99/wallcal/main/install.sh | bash
```

### A. From your computer, over Wi-Fi (SSH)

This is **two steps**: first you connect your laptop to the Pi, then you paste the install
command. The install command only works **after** you've connected. Pasted straight into
PowerShell, it runs on your laptop instead of the Pi and either fails or does nothing.

**Before you start:** the Pi is on and showing its desktop, and your laptop is on the
**same Wi-Fi** as the Pi.

**Step 1: Open PowerShell (Windows) or Terminal (Mac)**

- **Windows:** click Start, type `PowerShell`, and click **Windows PowerShell**. You get a
  dark window with a line like `PS C:\Users\YourName>`.
- **Mac:** press ⌘+Space, type `Terminal`, and press Return.

**Step 2: Connect to the Pi**

Type this, replacing `family` with the **username you chose in Raspberry Pi Imager**, then press Enter:

```bash
ssh family@wallcal.local
```

What you should see:

1. The first time, a question like *"Are you sure you want to continue connecting (yes/no)?"*.
   Type `yes` and press Enter.
2. `family@wallcal.local's password:`. Type your Pi password and press Enter.
   **Nothing appears while you type**, not even dots. That's normal; just type it and press Enter.
3. The line at the bottom changes to something like **`family@wallcal:~ $`**. Your laptop
   is now connected: anything you type runs **on the Pi**.

**Step 3: Paste the install command**

Copy the install command from above. In PowerShell, **right-click** inside the window to
paste (or press Ctrl+V); on a Mac press ⌘+V. Press Enter, and type your Pi password again if
asked.

Lots of text scrolls by for 10–20 minutes. Leave the window open. At the end it says
**All done!** and the Pi reboots, which closes the connection. That's expected.

**If step 2 doesn't work**

| What you see | What to do |
|---|---|
| `ssh : The term 'ssh' is not recognized` | Windows is missing SSH. Open **Settings › System › Optional features › View features**, search **OpenSSH Client**, install it, then reopen PowerShell. Or use option **B** below. |
| `Could not resolve hostname wallcal.local` | Your laptop can't find the Pi by name. Use its number instead (see *Finding the Pi's address* below): `ssh family@192.168.1.57` |
| `Connection timed out` or nothing happens for a minute | The Pi isn't reachable. Check that it's on, that both devices are on the same Wi-Fi (not a guest network), and that **SSH was turned on** in Imager. If not, use option **B**. |
| `Permission denied, please try again` | Wrong username or password. Use the ones you set in Imager; both are case-sensitive. |
| `curl : A parameter cannot be found that matches parameter name 'fsSL'` | You pasted the install command into PowerShell **before connecting**. Do step 2 first, wait for `family@wallcal:~ $`, then paste. |
| `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED` | You re-flashed the card. Run `ssh-keygen -R wallcal.local` and try again. |

**Finding the Pi's address**

- **Router app or website:** look at the list of connected devices for **wallcal** and note
  its address, like `192.168.1.57`.
- **On the Pi itself:** plug in a keyboard, press **Ctrl + Alt + T**, type `hostname -I`, and
  press Enter. The first number shown (like `192.168.1.57`) is the address.

### B. With a keyboard plugged into the Pi (one time)

1. Plug a USB keyboard into the Pi. A mouse is handy but optional.
2. Press **Ctrl + Alt + T** to open a Terminal window. With a mouse, you can instead click
   the black terminal icon at the top of the screen.
3. Type the install command above **exactly**, then press Enter. Type your password if asked.

### What happens next

The installer downloads everything (**10–20 minutes** the first time), then sets up:

- the time zone (Eastern)
- no screen blanking
- automatic start at power-on, and automatic restart if the app ever crashes
- night mode

Then it **reboots by itself**. After the reboot, the calendar fills the screen with a QR code.
You can unplug the keyboard.

---

## 5. Set it up from your phone

1. Make sure your phone is on the **same Wi-Fi** as the Pi.
2. Point your phone's camera at the QR code on the screen and tap the link. Or type the
   address shown under the QR code into your phone's browser (something like
   `http://192.168.1.42:8080`).
3. **Tip:** add the page to your home screen (Share › *Add to Home Screen* on iPhone,
   ⋮ › *Add to Home screen* on Android) so you can find it later to add photos.

Fill in each section, then tap **Save settings** at the bottom. After saving, the page checks
each connection and shows a ✓ or a ⚠️ message under it. The screen updates within a few seconds.

### Google Calendars

Each calendar needs its **secret iCal address**. You can only get this from Google Calendar
on a computer; the phone app doesn't show it.

1. On a computer, go to **calendar.google.com**.
2. Click the ⚙️ gear (top right), then **Settings**.
3. On the left, under **Settings for my calendars**, click the calendar you want (e.g. "Family").
4. Click **Integrate calendar** and scroll to **Secret address in iCal format**.
   Copy it. It's a long address ending in `.ics`.
5. Get it to your phone (email it to yourself), then on the phone page tap
   **＋ Add a calendar**, give it a name, pick a color, and paste the address.

Repeat for each calendar you want on the wall. Each one gets its own color.

> Keep these addresses private: anyone with one can see that calendar. If one ever leaks,
> click **Reset** next to it in Google Calendar and paste the new one on the phone page.

The screen checks for changes about **every 2 minutes**. Google itself can take a few minutes
(occasionally longer) to update the secret address after you add or change an event.

### Shopping list (Todoist)

1. In Todoist, create a project named **Shopping List** if you don't already have one.
2. Get your API token: in Todoist (web or desktop), go to **Settings › Integrations ›
   Developer**, then copy the **API token**.
3. Paste it into **Todoist API token** on the phone page. If your list has a different
   name, change **List (project) name**.

The screen shows the list's open (unchecked) items and checks for changes about every 2 minutes.
Check items off in the Todoist app as usual; they disappear from the wall.

### Weather

Type your **ZIP code** (like `11215`) or **city, state** (like `Brooklyn, NY`). After you
save, the page shows which place it found. Weather comes from Open-Meteo (free, no account)
and refreshes every 30 minutes, in °F.

### Screen and night mode

- **How is the monitor standing?** **Wide (landscape)** is right for the Acer on its stand.
  If you ever hang it tall, choose one of the **Tall (portrait)** options; the layout switches
  to match. If a tall picture comes out upside down, choose the other Tall option.
- **Night mode:** the screen turns off from **12:00 AM to 6:00 AM** by default. Change the
  times or turn it off here.

---

## 6. Adding photos

On the phone page, tap **＋ Add photos from your phone**. You can pick many at once from your
camera roll. Each photo is:

- turned upright (using the phone's rotation info),
- shrunk to about 1080 pixels on the long side,
- saved on the Pi. Nothing goes to the cloud.

The new photos join the slideshow right away. To remove one, tap ✕ on its thumbnail.
**Seconds per photo** sets how long each stays on screen (30 seconds by default). Photos
crossfade smoothly and are cropped to fill the frame.

iPhone photos are usually converted to JPEG automatically when you upload them. If one says
it couldn't be read, choose **Most Compatible** under *Settings › Camera › Formats* on the iPhone.

---

## 7. Countdowns

The pink strip at the top shows the next 3 countdowns, up to a year ahead, like
**"5 days until Mom's birthday"**, and **"Today!"** on the day.

There are two ways to mark an event as a countdown:

1. **Add `#countdown`** anywhere in the event's **title or description** in Google Calendar.
   For example, title it `Mom's birthday #countdown`. The tag is hidden on the wall.
2. **Use a whole calendar:** create a Google calendar called, say, "Countdowns". Add it on the
   phone page like any other calendar and tick **"Every event here is a countdown"**.

For a yearly event like a birthday, make it repeat every year. The countdown always shows the next one.

---

## 8. Adding shopping items with Alexa

The **"Your Mom"** Alexa skill can add items to your Todoist list.

1. In the **Alexa app**, go to **More › Skills & Games**, search for **Your Mom**, and tap
   **Enable**.
2. When asked, **link your Todoist account** and sign in.
3. If the skill lets you pick a list or project, choose **Shopping List**.
4. Say: **"Alexa, ask Your Mom to add bananas."**

The item appears in Todoist, and on the wall within about 2 minutes.

If items show up in a different Todoist project (such as Inbox), either move the skill's
setting to Shopping List, or type that project's name into **List (project) name** on the
phone page.

---

## 9. Night mode

At the night-mode start time (12:00 AM by default) the calendar **switches the HDMI signal off**,
so the Acer shows "No signal" briefly and then goes into its own standby, just like when a
computer sleeps. Refreshes pause overnight. At the end time (6:00 AM by default) the signal
comes back, the monitor wakes, and the calendar refreshes right away and shows the new day.

**How it's done, and how to check:** the app tries these, in order:

1. **HDMI signal off (standby)**, using the `wlopm` tool (the normal case)
2. **HDMI output disabled**, using `wlr-randr`
3. **Black screen**, only if neither of the above works (the monitor stays on, showing black)

The **Status** box at the bottom of the phone page shows **Night mode method** after the first
night, so you can see which one your setup used.

Outside night mode the screen never blanks or sleeps. To prevent burn-in, the whole layout
also shifts by a few pixels every few minutes.

---

## 10. Work mode

Work mode turns the screen into an office board. Pick it under **Screen › Screen mode** on
the phone page. Switch back to **Family** any time; your photos and shopping list are kept,
just hidden.

![Work mode](docs/screen-work.png)

| Card | What it shows |
|---|---|
| **Bids due** (biggest) | Open bids, soonest first, with a live countdown ("2 days 4 hrs"), the GC, location, number of addenda and status. **Red** = due within 48 hours, **amber** = within 7 days. A bid disappears 1 day after its due time. |
| **To Do** | Tasks grouped by list. Flagged emails get their own group (✉). Overdue tasks are **red**, high-importance tasks have a ★. |
| **Today** | Meetings from the work feed, plus any calendars you added on the phone page (for example an Outlook calendar, see below). Duplicates are shown once. |
| **Replies & addenda** | Emails waiting for your reply, new addenda and new quotes from the last 7 days. |
| Top bar | Date, time and weather as usual, and a summary ("2 bids due within 48 hrs · 3 overdue"). |

Night mode, the anti burn-in shift and the "Offline · updated …" notes work the same as in
Family mode.

### How the work data gets to the Pi

**The Pi never signs in to Microsoft, Outlook, Azure or your work account.** Instead:

```
 work computer                      GitHub (PRIVATE repo)              Pi on the wall
 a job you set up  ── pushes ──►   work-feed.json        ◄── reads ──  every 5 minutes,
 (has your mail)                                                       read-only key
```

1. Something on your side (for example a scheduled job on your work computer that can
   already see your mail and calendar) writes a file called `work-feed.json` and pushes it
   to a **private** GitHub repository. That job is not part of WallCal. The file format is in
   [docs/work-feed.md](docs/work-feed.md).
2. The Pi has its own **read-only** key for that one repository. Every 5 minutes it downloads
   the latest version (only the newest copy, no history) into `~/.local/share/wallcal/feed`
   and shows it. If GitHub can't be reached, it keeps showing the last good copy.

### Set it up

1. **Make the private repo.** On github.com: **＋ › New repository**, any name (for example
   `wallcal-feed`), choose **Private**, and create it. Point your job at it so `work-feed.json`
   shows up in the repo.
2. **Copy its SSH address.** On the repo page click the green **Code** button › **SSH** tab and
   copy the address. It looks like `git@github.com:OWNER/REPO.git`.
3. **On the phone page, under Work feed:**
   1. Paste the address into **Feed repo**. Leave **File in the repo** as `work-feed.json`
      unless your job puts it somewhere else (for example `feeds/work-feed.json`).
   2. Tap **Create key**, then **Copy**.
   3. On GitHub, open the repo › **Settings** › **Deploy keys** › **Add deploy key**. Title:
      `WallCal (read-only)`. Paste the key. **Leave "Allow write access" unchecked.** Click
      **Add key**.
   4. Back on the phone page tap **Save settings**, then **Test connection**. You should see
      ✓ *Connected*. If not, it shows git's exact error (see [Troubleshooting](#12-troubleshooting)).
4. **Pick Work** under **Screen › Screen mode** and tap **Save settings**. The screen switches
   within a few seconds and the first download takes a few more.
5. **Set a PIN** (recommended). An office Wi-Fi is shared, so under **Phone page PIN** pick 4
   to 12 digits. See [Good to know](#13-good-to-know).

**Optional: an Outlook calendar.** If your company allows it, Outlook on the web can publish a
calendar as an ICS link: ⚙️ **Settings › Calendar › Shared calendars › Publish a calendar**,
choose **Can view all details**, **Publish**, and copy the **ICS** link. Add it on the phone
page like any other calendar (under **Google Calendars › Add a calendar**; any `.ics` link
works). Its events appear in **Today**. Many companies turn this off; then the meetings from
the work feed are enough.

### "Feed not updated since …"

The top bar turns red with **Feed not updated since 9:40 AM** when the file's `generated_at`
time is too old:

- on weekdays between 8 AM and 6 PM: older than **3 hours**;
- otherwise (nights and weekends): older than **36 hours**.

That means the job on your side stopped pushing; the Pi is fine. If instead it says
**Offline · updated …**, the Pi can't reach GitHub and is showing its last good copy.

### Try it without a feed

```bash
python -m wallcal.app --demo work --windowed 1920x1080
```

shows the Work screen with made-up sample data.

## 11. Automatic updates

**Automatic (default):** every night around **3 AM**, while the screen is off, the Pi
checks GitHub for a new version and installs it. You'll find a switch for this under
**Updates** on the phone page. The **Status** box there shows the installed version, when it
last checked, and what happened.

It's careful:
- It does nothing if there's nothing new.
- It never overwrites changes made on the Pi. If files in `~/wallcal` were edited there, it
  skips the update and says why.
- It tests the new version before switching to it, and checks that the screen and phone page
  come back afterwards. If they don't, it **goes back to the previous version** by itself and
  won't retry that version until a newer one is published.
- If the Pi was off at 3 AM, it checks the next time it's on.

**Update right now:** connect like in [step 4A](#a-from-your-computer-over-wi-fi-ssh)
(or open a Terminal with a keyboard), then run:

```bash
~/wallcal/update.sh
```

Your settings and photos are kept either way. To see the update history:

```bash
journalctl --user -u wallcal-update --no-pager -n 50
```

## 12. Troubleshooting

**The screen shows the desktop, not the calendar.** Give it a minute after power-on. If it
never appears, restart the app over SSH with:

```bash
systemctl --user restart wallcal
```

To see what went wrong, watch the app's log:

```bash
journalctl --user -u wallcal -n 50 --no-pager
```

**I lost the phone page address.** It's the Pi's address followed by `:8080`. Find the Pi
(`wallcal`) in your router's app, or try `http://wallcal.local:8080`. The QR code also shows
in the photo window whenever there are no photos.

**A card says "Offline · updated 9:41 AM".** The Pi couldn't reach that service, so the screen
is showing the last good data. It retries every 2 minutes (weather: every 30). Check the
**Status** box on the phone page for the exact problem.

**"Can't reach your calendar" / 404.** The secret address was copied incompletely, or it was
reset in Google. Copy it again (see [Google Calendars](#google-calendars)).

**"Todoist rejected the API token."** Copy the token again from Todoist Settings › Integrations
› Developer and paste it on the phone page.

**"No Todoist project named …"** The message lists your projects. Type the exact name into
**List (project) name**.

**The picture is sideways or upside down.** Change **How is the monitor standing?** on the phone page.

**No picture at all.** Check that the cable is in **HDMI0** (next to the power port) and that the
monitor's input is set to **HDMI** (use the buttons on the monitor).

**Work feed: "Permission denied (publickey)" or "Repository not found".** GitHub doesn't
accept the Pi's key for that repo. Check the key is under **that repo's** Settings › Deploy
keys (not your account's SSH keys, and not a different repo), and that the address is right.
GitHub says "not found" for private repos it won't show you.

**Work feed: "Host key verification failed".** GitHub's server key changed or something is
in the way. If you trust the network, reset it with `rm ~/.config/wallcal/feed_known_hosts`
and test again.

**Work feed: "… isn't in the feed repo (yet)".** The repo is reachable but has no file at
**File in the repo**. Check the name and folder, or wait for your job's first push.

**Work feed: "isn't valid JSON".** The file in the repo is broken. The screen keeps the last
good copy until a fixed one is pushed. Items with missing required fields are skipped and
counted in the top bar ("2 item(s) skipped").

**Forgot the phone page PIN.** Connect to the Pi (step 4A) and run:

```bash
~/wallcal/.venv/bin/python -m wallcal.web.server --clear-pin
```

**Restart everything:** unplug the Pi's power, wait 5 seconds, plug it back in.

---

## 13. Good to know

- **Privacy:** by default the phone page has **no password**: anyone on the same Wi-Fi can
  open it. You can set a **PIN** on the phone page (recommended in Work mode). The PIN is
  stored only as a salted hash, phones stay signed in for 90 days, changing it signs out the
  other phones, and after 5 wrong tries it makes you wait a minute. Either way, don't open
  port 8080 on your router to the internet. Your settings, including the Todoist token, are
  stored on the Pi in `~/.config/wallcal/settings.json` (readable only by you).
- **Work feed key:** `~/.config/wallcal/feed_key` (readable only by you). It is a deploy key
  for one repository and can only read. To stop the Pi reading the feed, delete the key on
  GitHub (repo › Settings › Deploy keys).
- **Where things are stored:** photos in `~/.local/share/wallcal/photos`; the last good data
  (used offline and after a reboot) in `~/.local/share/wallcal/cache`.
- **Time zone:** Eastern time (America/New_York).

---

## 14. For tinkerers

| Path | What it is |
|---|---|
| `wallcal/app.py` | Screen app entry point (PySide6 / Qt Quick) |
| `wallcal/backend.py` | Refresh timers, offline cache, night mode, burn-in shift, photo order |
| `wallcal/qml/` | Screen layout. `Main.qml` holds every window's size and position (landscape and portrait). |
| `wallcal/calendar_source.py` | iCal download, recurring-event expansion, view model |
| `wallcal/todoist_source.py` | Todoist API v1 (paginated) |
| `wallcal/weather_source.py` | Open-Meteo geocoding and forecast |
| `wallcal/work_feed.py` | Work feed: deploy key, shallow clone/fetch over SSH, lenient parsing, staleness |
| `wallcal/work_view.py` | Work screen view model: bid countdowns and colors, task groups, today, inbox |
| `docs/work-feed.md` | The `work-feed.json` format |
| `wallcal/display_control.py` | Rotation and HDMI power (Wayland `wlr-randr`/`wlopm`, X11 `xrandr`/`xset`) |
| `wallcal/web/` | Phone setup page (Flask, port 8080) |
| `systemd/` | User services: `wallcal` (screen) and `wallcal-web` (phone page), both auto-restart; `wallcal-update.timer` (nightly update) |
| `scripts/auto-update.sh` | Nightly update: fetch, safety checks, self-test, health check, rollback |
| `scripts/lib-update.sh` | Steps shared by `install.sh`, `update.sh` and `auto-update.sh` |

Try the layout on any Linux/Mac computer with sample data:

```bash
python -m wallcal.app --demo --windowed 1920x1080
python -m wallcal.app --demo work --windowed 1920x1080
```

Run the tests:

```bash
python -m pytest tests
```

**Changing window sizes:** in `wallcal/qml/Main.qml`, the `l…` values (`lTodayW`, `lTodayH`,
`lMiddleW`, `lMonthH`, `lHeaderH`, …) control the landscape layout and the `p…` values control
portrait. They are in pixels for a 1920×1080 (or 1080×1920) screen. The `w…` values
(`wBidsW`, `wMiddleW`, `wTodayH`) size the Work layout.
