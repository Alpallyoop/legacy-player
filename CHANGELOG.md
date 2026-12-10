# Changelog

All notable changes to Legacy Player are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version numbers follow
[Semantic Versioning](https://semver.org/) (the app is still 0.x, so any release may change behaviour).

Each release on GitHub has the downloadable app, its SHA-256 sums and a build attestation
([docs/RELEASE.md](docs/RELEASE.md)). Releases before 0.7.47 were described only in their commit messages; the
summaries below are taken from those.

## [Unreleased]

To be released as **0.7.51**. It joins the two lines of work since 0.7.47: the v0.7.49 and v0.7.50 work published on
`main` (0.7.50 was tagged but never released) and the work kept on the maintainer's computer (prepared as 0.7.48,
never released), with everything since. The merge is described in `docs/audits/MERGE_2026-11-04.md`.

### Added

- **A footer bar.** The controller pill ("No pad · Arrow keys") and the online pill sit in a bar at the bottom, with a
  small glitching TV in the middle that enters TV mode. TV mode is no longer a top tab, and Home has the same little TV
  next to the welcome ("Enter TV mode" on hover).
- **Side navigation** opens when the mouse rests on the left edge, or when a controller or the arrow keys go left
  past the first thing on the page.
- **Notifications.** A bell at the top right collects friend requests, invites and messages; a pop-up opens the right
  Friends tab. The Online menu no longer holds friends items.
- **Friends page in tabs**: Overview, Friends, Messages, Requests, Invites and Blocked. The header shows how many
  friends are active (green) and inactive (grey) and, at the far right, your friend code hidden behind an eye, with a
  copy button once shown.
- **Profile menu** with your card (online status, friend code), shortcuts, Fast start server, and collapsible Theme,
  Background and Martin sections. **Martin can wear a collar** in eight colours.
- **Display and video** now holds where games open (grouped by Nintendo, PlayStation, Xbox and all-in-one emulators,
  each with Ask / Full screen / Window) and the picture for every console in one page, plus a **test bench**: pick a
  game (the disc drive opens and closes), press Start, watch a demo play at the chosen resolution with your picture
  settings live, go full view, or try it in the real emulator.
- **Preferences in tabs** (Look, Home, Play, Audio, TV mode, Overlay) with a line saying what each holds; every section
  opens and folds and stays the way you left it. Settings groups fold the same way.
- **Audio**: app volume (TV mode sounds and tests), game volume and mute-when-in-the-background for RetroArch, and a
  speaker and microphone test.
- **Controllers**: "Who plays" shows Player 1 to 4 and the device each uses (Player 1 also has the keyboard and mouse);
  the mapping device list says which player each pad is; keyboard keys are mapped in the same boxes as a controller and
  light up when held; and a **peripheral lab** tries every pad, the keyboard, the mouse, the speakers and the microphone
  (nothing is recorded or sent).
- **Controls set up when a game starts** (Preferences > Play > Controllers, on by default): connected pads become the
  next free players and RetroArch gets each player's pad and your keyboard keys; Dolphin's GameCube pads follow the same
  switch. New setting **Left stick also moves the d-pad**: only for consoles that had no stick (default), never, or always.
- **Storage** by drive, by console and game by game, sortable biggest or smallest first, with a search, drill-in, and
  Show in folder.
- **The app opens on the monitor you play on** (the one chosen for games, else the one the mouse is on) at a size that
  suits it, instead of a fixed 1280x860.
- **Themed dropdowns** everywhere instead of the system's grey ones, console icons on filters, the engines table and
  the waiting room, and the emulator cards on Home and Setup drift slowly across, with Martin licking his paws where a
  card would be missing.
- **Esc in TV mode** asks once more with "Exit and don't ask again", or leaves straight away (setting).

- **Drag a game onto a collection, like Steam.** In the Library, drag a game by its cover: its cover art follows the
  pointer and a bar appears at the top with "DRAG HERE to remove (the game) from the (collection) collection" when you
  are looking at a collection or Favorites, "DRAG HERE to add (the game) to FAVORITES", and "DRAG and HOLD HERE to
  view all collections", which opens a list of every collection (and New collection) to drop on after a moment. The
  collection chips and the Favorites button take drops too. Esc cancels. Only drags that start from a game card are
  accepted, and a file or link dragged in from another program no longer makes the window navigate away from the app.

### Security

- **The installer checks the update signature.** `install.ps1` (and `lp install`) verifies the maintainers' Ed25519
  signature on the release before unpacking it, like the app does before an update, and refuses an unsigned release
  from 0.7.51 on.
- **Windows: a program on PATH is never taken from the current folder**, even where Python's own lookup would; and a
  server answer the client never reads now frees its connection slot on Windows too (big answers go out in pieces).
- **Security audit of 5 December 2026** (`docs/audits/AUDIT_2026-12-05.md`):
  - **The problem-report receiver** limits wrong admin tokens (10 per address in ten minutes; then even the right one
    waits) and reports (10 per address a minute, so one sender can not use up everyone's budget), refuses an admin
    token shorter than 16 characters, sends protective headers with its console, and has `--trusted-proxy` (the
    compose file uses it) so limits count the address Caddy saw rather than Caddy's own.
  - **Windows' own programs are started by their full path** (PowerShell, netsh, taskkill, tasklist, cmd, clip,
    explorer, icacls, ping), and programs found on PATH (Tailscale, winget, emulators, the browser, git) never from the
    current folder. Windows looks there first, so a planted `powershell.exe` in the folder Legacy Player was started
    from would have run, also as the update helper.
  - **The page's session cookie is scoped to the window's own random address** (`/w/<id>/`). Cookies are not kept
    apart by port, so another web service on this computer that the browser visited was sent it (open item of the
    6 November audit).
  - **Servers:** a room holds at most 32 invite codes that still work (a host asking for codes in a loop could fill the
    server's memory); an IPv4 address seen as `::ffff:a.b.c.d` is counted as itself, not with every other IPv4 address;
    the admin token, access key and meeting-point secret are owner-only on Windows too.
  - `tools/read_reports.py` no longer prints control characters from a stranger's report to the terminal.

- **Security audit and stress test of 6 November 2026** (`docs/audits/AUDIT_2026-11-06.md`; about 110,000 hostile
  requests and calls against the launcher, three kinds of server and the friends service, all on this computer):
  - **A match tunnel let in a guest nobody had given a key to.** An unknown guest was answered with an all-zero stand-in
    key, so any client that sent that key got in. It now gets a random key and the handshake fails.
  - **A friends service could get the key of another conversation by tricking a report.** A report now opens each
    message against its own conversation and author.
  - **Friend secrets are kept only as a hash** in the friends service (older files convert on first start), and the
    file is owner-only on Windows too. Public keys that would break everyone's messages are refused, and a bad key says
    so instead of crashing a chat. A flood of made-up reports can no longer push real, open ones out. A TOTP code written
    in other scripts' digits no longer gets a different answer. New `--trusted-proxy` for a service behind a proxy on
    the same computer, so its limits count the real client.
  - **Uninstall never walks into a linked (symlink or junction) emulators folder** and no longer treats any folder with
    an `emulators` subfolder as its own. Games and chosen save folders inside the data folder always stay.
  - **Servers:** wrong guesses at invite codes and the access key are counted per IPv6 /56 (was /64, which gave
    whoever holds a /48 65,536 separate budgets); a guest that pairs at the meeting point and then says nothing is
    dropped after 10 seconds instead of keeping a slot.
  - **Connecting to a friend's server through a meeting point needs the meeting-point permission** (version 3 of it:
    asked again). Joining shows that meeting point the address you connect from, so it now asks first.
  - **Updates:** the file is hashed again right before it is unpacked; a 7-Zip package that unpacks to more than 4 GiB is
    refused before anything is written.
  - **The launcher's own page server** refuses a request from another site even with the token, reads the media type
    exactly, answers a body nested hundreds of thousands deep with an error instead of a crash, and tells the browser
    not to send referrers or share resources across sites. A text such as "false" is no longer taken as a yes for
    uninstalling a game or Legacy Player.
  - **Problem reports scrub more:** keys written like `server_access_key=`, Bearer tokens and "password is ...", IPv6 and
    IPv4 addresses next to labels, full stops or letters, friend codes, other computers' names, `Name#1234` tags, and
    names hidden with invisible characters.

- **Security audit of 4 November 2026** (`docs/audits/AUDIT_2026-11-04.md`):
  - The friends service can no longer get a room's server code or read new messages by listing a made-up friend or
    swapping a key. After a key change, nothing is sent until you tap "We compared it, it matches".
  - Messages can't be moved to another thread, shown under another name, or shown twice.
  - Removing, blocking or leaving the friends service deletes only your own copy, so you can still report someone who
    did.
  - Uninstall no longer deletes a logs folder you picked: only Legacy Player's own log files in it.
  - Servers drop clients that stop reading, cap the size of ids and text, limit handshakes and parked connections per
    network, close a kicked player's relay pipe, and give meeting-point friends their own share instead of one lockout
    for all of them.
  - Releases: no injectable tag names, actions pinned by commit, least-privilege jobs, and hash-locked build packages.
    A staged update is checked again before it is applied.
  - The router (UPnP) code refuses redirects. The firewall change runs no script file. DAT files can't declare
    entities in any encoding.
  - The launcher page has a stricter CSP, no cached covers, and safe links only.
- **Updates are signed.** The updater refuses a release without a valid Ed25519 signature from the maintainers' key
  over its tag, file name and SHA-256, and the release workflow signs it with the `LP_UPDATE_SIGNING_KEY` secret
  (`docs/RELEASE.md`, "Update signing"). Copies older than this release can't check it; from this release on they do.
- **New server codes without a key carry an 80-bit pin** (the LP2 form) instead of the short form's 40 bits. Old codes
  still work.
- **Friends page:** a friend this computer didn't add shows "not added here" (your room's code isn't sent to them).
  A conversation with someone who left the friends service says so, and can still be reported.
- **No player's address is shown to another player any more.** Sharing your server makes an `LP3-` server code that
  holds no address of your computer: your server listens on your computer only and keeps a few connections open to a
  meeting point, which passes friends through to it (`server/rendezvous.py`). Everything inside is encrypted end to end
  between your friend's app and your server. "New code" changes the token, so older codes stop working at once.
  Without a meeting point, sharing reaches your home network only, and that code holds only your home-network
  address. Decided in `docs/decisions/ADR-0002_LAUNCHER_SCOPE_AND_ADDRESS_PRIVACY.md`.
- **Every match goes through the relay.** Dolphin NetPlay now runs through it too: its UDP datagrams travel inside the
  match's encrypted tunnel, and every Dolphin connects to its own computer (`adapters/dolphin/udp_relay.py`). Servers
  refuse a direct address or a Dolphin host code, so an older app can not publish one, and they drop any address sent
  in room statistics.
- **Relay through an encrypted server lost the server's encryption.** Python's ssl module takes the raw socket away
  from a TLS socket that is wrapped again, so a match relayed through a shared (TLS) server was sent with only the
  match's own encryption, and in practice did not connect. A socket bridge now keeps both layers (`lobby_client.bridge`).

- **A built-in meeting point.** `PUBLIC_SERVER_CODE` now names the meeting point the maintainers run (AWS Lightsail,
  `docs/HOSTING_PUBLIC_SERVER.md`). It is used only after the player allows it under Permissions.
- **Fixed in the first test across two real networks** (a home computer and a server elsewhere, meeting only through
  the meeting point):
  - The meeting point kept each finished lobby call open until the far server's 30 s idle timeout, so a friend hit
    the per-address limit and was refused. When either side ends now, both end.
  - A guest who joined right after the host published a match could find no relay slot. Hosts now re-park at once,
    and the relay waits up to 10 s for one.
  - A Dolphin guest's first datagram is held instead of dropped.
  - Calls through the meeting point try again briefly when all of the host's parked connections are busy. Each
    server now parks 4.

### Removed

- Removed because each one showed addresses: direct matches and hole punching (`launcher/punch.py`), Dolphin's
  traversal server and host codes, opening the router (UPnP; ports opened earlier are closed), putting an IPv6 or
  Tailscale address in the server code, the Tailscale private link, and running a friends service on your own computer
  (its link held your address; friends live on your game server). An older yes for any of these is withdrawn at
  start-up and recorded in the permission history as "retired". `launcher/reach.py` and the settings "Allow direct
  connections", "Use the private link", "Address friends use", "Open my router" and "Encrypt match traffic" (every
  match is encrypted) are gone. Update everything leaves Tailscale alone.

### Changed

- The permission "Shared server when mine can't be reached" is now "Meeting point for friends outside my home"
  (version 2: asked again). "Share my room with friends" says that codes hold no address (version 2).
- PSP and 3DS online steps say home network only (their own modes are direct and can not be relayed).
- The launcher's scope is approved and `docs/canonical/` has `IDENTITY.md`, `SPEC.md` and `CURRENT_STATE.md`;
  proposals 0001 to 0004 and the two October governance proposals are decided.
- A server code that starts with `LP-3` or `LP-2` is no longer mistaken for an `LP3-`/`LP2-` code when typed without
  dashes.

### Fixed

- **Moving the stick pressed the d-pad or A in RetroArch.** Each digital control is now written with exactly one input
  and its other kind cleared, the sticks and triggers are written as analog inputs, and the mapping panel no longer
  takes a stick nudge for a button or the d-pad.
- **D-pads on DirectInput pads did nothing in RetroArch**: a mapped pad that is not in the standard layout (its d-pad a
  hat switch) is now written too, instead of being left to RetroArch's guess.
- **Doctor chat bubbles cut long text off**; they now wrap to as many lines as needed.
- **The Controllers page showed nothing under "Your controllers"** until a pad was connected; it now says none is.
- The page behind TV mode kept animating unseen; it now pauses.
- **Self-update fails closed on a bad release.** An empty or malformed `.sha256` file, a download that is not the size
  GitHub lists, or a download over 1 GB now stops the update with a plain message and installs nothing (an empty
  checksum file used to crash the update with an internal error).
- **Emulator downloads say when GitHub lists no checksum.** Older GitHub uploads have no listed digest; the install log
  now says that only the size was checked and records the download's SHA-256, instead of skipping the check quietly.
- The documentation index lists `docs/GITHUB_OWNER.md` (the doc-index test failed without it).
- The TV mode layout test leaves full screen before resizing the page; newer Chromium refuses to resize a full-screen
  window, which made the test fail on some runs.

### Changed

- `.gitignore` also keeps `.env.*` (except `.env.example`), `*.pem`, `*.pfx` and `*.p12` files out of the repository.
- Unused imports removed from `launcher/` and `server/`. README has a "Working remotely" section; ROADMAP's status line
  names the current version.

### From the 0.7.50 work (tagged on `main`, never released)

- **The server no longer holds the match key.** The host publishes only a public key; each guest makes a throw-away
  key pair and both ends work out the same key (X25519), so a lobby or relay that only passes bytes along never sees
  it. This now covers Dolphin matches too. A server that actively swaps keys could still sit in the middle. A new guest
  still accepts an older host's key.
- **Uninstall never deletes games or chosen save folders** that sit inside the data folder.
- **Safer update swap.** A signed install only accepts an update signed by the same publisher; a failed swap puts the
  old program and its old libraries back; only the old program is stopped, by its process number.
- **Release signing only for `main` and version tags.** A manual run of the release workflow on another branch builds
  an unsigned test zip and gets neither the signing identity, the certificate secrets nor the update signing key.
- **Controller mapping looks like Dolphin's** (from 0.7.49), now with hat-switch D-pads, stick plots with names, and
  boxes that say what they are bound to. A diagonal on a hat D-pad is one move, like the stick.

### From the October work on the maintainer's computer (prepared as 0.7.48, never released)

**Changed**

- **Legacy Player opens on Home again.** TV mode is a start-page choice (Preferences > Home page). A saved "TV mode"
  start page from the old default is reset to Home once.
- **Martin, whole.** The TV mode intro shows Martin standing in the middle of the screen, full body, paws held at his
  chest and tail up; the TV welcome screen uses the same picture.
- **Everything in the project folder.** `lp.cmd install` installs the program into the checkout's `app\` folder (with
  its `LegacyPlayerData`) instead of AppData; `-Dest` picks another folder. `lp.cmd remove-old` removes an older copy
  from `%LOCALAPPDATA%\Programs\LegacyPlayer` once its files were moved. `lp.cmd source` and the new `lp.cmd test`
  keep temporary files and caches in `.tmp\` and `.cache\` inside the checkout.

**Fixed**

- **Controller in TV mode.** One reader for every controller (every 16 ms, also when the window is covered) replaces
  six separate loops: quick taps register, held directions repeat, any connected pad works (also in dialogs), pads
  without the standard layout (hat-switch D-pads) work, a player's in-game button remap no longer changes the menus,
  lost focus comes back on the next press, and TV mode no longer runs hundreds of animations that slowed input.
  A hint appears when another window is in front. Hold Back + Y for 2 seconds (or Controllers > Input check) to see
  what the controller sends.
- **The app window no longer signs in to Microsoft Edge or syncs.** Edge signed the window's own profile in to the
  Windows account by itself ("We are now syncing your browsing data"); the window now starts with sync, sign-in and
  background networking switched off.
- Long folder paths (for example in "Moving your files") wrap instead of running out of the box.
## [0.7.49] - 2026-10-19

### Changed

- **Legacy Player opens on Home, not in TV mode.** TV mode is still one press away (F11, the TV mode tab, Games > TV mode,
  the Guide button) and can be chosen under Preferences > Home page > "Open Legacy Player to". Anyone who already chose a
  start page keeps it.
- **Martin has a body.** In the TV intro he now looks over the edge with his chest and both paws attached to him (before,
  the paws floated beside a bare head). On Home, in TV mode's welcome and on the goodbye screen he is a whole cat with a
  tail, and the goodbye wave comes from his own shoulder.
- **Controller mapping looks like Dolphin's.** Configure > Controllers > Map buttons opens a panel with a device picker,
  boxes for Buttons, Shoulders and triggers, D-Pad, the two sticks and System, each showing what is bound. Click a box and
  press the button on your pad (right-click or Delete clears it, Esc cancels); "Map everything in order" asks for each
  button in turn; the boxes and the stick plots light up live. It works with a controller too.

### Fixed

- **Controller in TV mode.** A slightly diagonal stick push is one move, not two; pads that send the D-pad as a hat axis
  (many pads the browser does not recognise) now move TV mode.
- **Release workflow.** The tag `v0.7.48` was pushed on a commit whose `VERSION` was still 0.7.47, so the "tag must match
  the app version" step stopped the release. This version is 0.7.49 and the workflow's message now says how to fix a wrong
  tag. Delete the stale tag once with `git push origin :refs/tags/v0.7.48`.


## [0.7.47] - 2026-10-12

This release acts on the re-audit of 0.7.46 ([docs/audits/AUDIT_2026-10-12.md](docs/audits/AUDIT_2026-10-12.md)):
consent that is checked before every action, friends that work wherever the game works, and a TV mode you can run
with only a controller.

### Added

- **Permissions.** Everything Legacy Player does that reaches outside your computer or changes something on it is a
  permission of its own (18 of them, listed in `launcher/consent.py` with the exact words the app shows). Each one is
  off until you allow it. When an action needs a permission you have not given, a box opens that says what is sent,
  to whom, what changes on your computer and how to undo it, then tries again once you allow it (keyboard, mouse or
  controller; "Not now" is picked first).
- **Permissions page** (Account > Permissions, and Help > Privacy and permissions). Shows each permission, whether it
  is allowed, when you decided, Allow / Turn off, and an append-only history of every decision. Turning a permission
  off switches its settings off and undoes what it can: it closes router ports, removes the firewall rules, stops the
  friends service it runs, puts your own Dolphin pad file back, and takes an IPv6 or Tailscale address out of your
  server code. It tells you what stays and how to remove it.
- **Versioned consent.** Each permission has a version. When what it does changes, your earlier yes no longer counts
  and the app asks again ("Please review N permissions" on Home and in the doctor's check-up).
- **Friends through the host's game server, with no setup.** With no friends link set, your friends list lives on the
  multiplayer server you are connected to: your own, or the friend's server you joined with a server code. Press
  "Get my friend code" on the Friends page. Friends traffic uses the same encrypted, certificate-checked connection
  as the game, so friends work wherever the game does. The host moderates it from the Moderation tab. A separate
  friends service (a friends link, or one you run on this computer) is still there as the advanced option.
- **Friends in the background.** While friends are in use, the app checks in every 30 seconds, even with the window
  closed to the tray, so friends still see you online. A new message, friend request or invite is announced once: a
  tray notification while the window is closed (a click opens Friends), or a notice in the app.
- **TV mode controller sheets:** Get emulators (shows which consoles still need one and gets them, asking for the
  download permission first); Friends (accept or decline requests, read and answer messages and group chats with the
  on-screen keyboard; LB / RB change tabs); Join a friend's server (type their server code); and a live room lobby
  (who is in, ready, start the match, leave or close the room).
- **Controller on desktop pages.** A page opened from TV mode works with the controller: the D-pad or stick moves to
  the nearest button, A presses it, B goes back to TV mode, LB / RB scroll.
- TV mode shows more: console rows past 300 games get an "All N games" tile, the game picker pages by 120, search
  shows 60 results and a count of the rest.
- Documentation: this changelog, [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md),
  [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for players and [docs/RUNNING_LOCALLY.md](docs/RUNNING_LOCALLY.md) for
  running from source. `tools/check_links.py` checks every relative link and anchor in the Markdown files (run by
  `tests/test_doc_links.py`), and `tools/check_ui_syntax.js` syntax-checks the UI's script blocks.

### Changed

- **Console mode is merged into TV mode.** Its tab and menu entry open TV mode, and a start page of "Console mode" now
  opens TV mode. "The last page I used" can return to TV mode.
- **The Privacy page is now the Permissions page** (same place in the menus).
- Things that go online or change your computer are now off until you agree, including opening your router for
  friends (UPnP), the start-up network test, the shared-server fallback, sharing your room with friends, and writing
  Dolphin's GameCube pad file. If you used an older version, anything that was switched on waits for you to look at it
  again; nothing runs until you do.
- The welcome screen lists every permission with nothing ticked; skipping it allows nothing.
- Name tags use a random number made for each server, so servers cannot link you; the install id is no longer sent.
- Hole punching (a direct route next to the relay) asks you for every match.
- Inviting a friend is refused with a clear reason when friends can not reach the room's server.
- Home and the doctor no longer count PC games as a console; Storage says "1 game", not "1 games".
- The server controls no longer capture the whole app's output while they run.
- [PRIVACY.md](PRIVACY.md) matches the code: opening the router (UPnP) has no Windows prompt, and a server code contains
  the host's address.
- Documentation refreshed: README quick start, roadmap, launcher work packages and requirements, documentation index.

### Fixed

- TV mode's Friends opens the permission box and gets your friend code itself, instead of waiting forever or sending
  you to the desktop page.
- Saying no to a permission is an answer: it is no longer listed under "Please review" (a no for one friends address
  still asks again for another).
- Clearing a friends link no longer hides friends that live on your multiplayer server.
- The in-app uninstaller also removes the Start menu shortcut when it removes the program; the installer takes
  `-NoShortcut` to skip making one.
- Settings are written from a snapshot, so a background friends check-in can't change them half-way through a save.

- **TV mode double press.** One press is one press: the A that opens a dialog is no longer read again inside it, so
  "Quit Legacy Player" no longer quits on a single press and "More about this game" stays open. The B that closes a
  dialog no longer also closes the TV sheet under it.
- A rescan forgets the emulator list inside the scan lock, so two scans can no longer mix their results.
- Friends' pinned keys and the "run a friends service" choice now survive a restart.

### Security

- Consent is enforced in Python, not just in the page: every outbound or system-changing action goes through one
  check (`LauncherApp._need`), and turning a setting on is not a yes. A yes comes only from the permission dialog.
  Tests check that each action is refused, and does nothing, without its permission.
- Server codes are never stored in plain text on a friends service: the code in an invite is sealed end to end for the
  invited friend, a shared room's code is sealed for the friends online, and on a game server's own friends list no
  code is sent at all. Plain server codes from older apps are dropped.
- Making a new friends identity on a game server needs that server code's key and is limited per address.

### Removed

- The separate Console mode page (TV mode replaces it).
- Endpoints the app never called: `api_find_games`, `api_private_link`, `api_monitors`. `api_network_check`,
  `api_dolphin_pads` and `api_engines_scan` are now internal helpers.
- The friends moderation branches `set_key` / `forget_key`, which nothing used.
- The old `privacy_ok` record. It is moved into the new consent record as a yes for an old version, so the app asks
  you to look again.

## 0.7.38 to 0.7.46 - 2026-10-10 to 2026-10-11

- **0.7.46:** the release passes its Windows tests; the installer takes both the folder build and the older single-exe
  releases; BIOS search no longer lists a file twice; a leftover `instance.json` can no longer block startup.
- **0.7.45:** TV mode (the default start page) with a retro-TV intro; library tools (hidden games, right-click Rename
  and Open with, tags, release years, series, filters, official names); Steam and Epic detection and local art;
  DAT game lists you supply; every file kept in Legacy Player's own folder or one you pick, with a one-folder Windows
  build; friends with end-to-end encrypted messages, group chats, honest reports and a moderation console behind a
  password and authenticator code; holiday towns.
- **0.7.44:** fixes from a full audit; restart and quit close the old window; updates check in the background; the
  GitHub account is Alpallyoop.
- **0.7.43:** updates download, check their SHA-256, install and restart by themselves; run and moderate a friends
  service on your own computer with one click.
- **0.7.42:** friends moderation (reports, time-outs, bans, word filter); Server info moves to the Servers page.
- **0.7.40 and 0.7.41:** Legacy Player World themes, each place by day and by night.
- **0.7.39:** a separate switch for every online feature, a privacy check by the doctor, and a full Friends area
  with inbox and blocking.
- **0.7.38:** audit fixes.

## 0.7.26 to 0.7.37 - 2026-10-08

- Direct computer-to-computer matches with TCP hole punching and the relay as automatic fallback (0.7.27).
- Server addresses are never printed in messages; the network test says when it is done (0.7.28).
- A slim in-game overlay with server controls; tray server code; notices in the app (0.7.29).
- Background styles, the doctor's desk computer, a tray that follows server changes (0.7.30).
- Update everything: the app, engines, Tailscale and games in one go, with a checklist (0.7.31).
- Manage Steam and PC games (hide, stores, pictures) (0.7.32); background picker in the Account menu (0.7.33).
- The in-app updater updates the copy that is running and keeps its window open on failure (0.7.34).
- A "Join a friend" card first on Servers (0.7.35); the title bar takes the theme colour on Windows 11 (0.7.36, 0.7.37).

## 0.7.6 to 0.7.25 - 2026-10-07 to 2026-10-08

- The server starts itself; a live server panel with the server code; automatic join (0.7.6).
- GameCube online play fixes; Dolphin game folders added for you and checked by the doctor (0.7.8 to 0.7.11).
- An optional encrypted private link for Dolphin over Tailscale, set up from the app (0.7.12, 0.7.13, 0.7.15).
- An optional Azure Artifact Signing step in the release workflow (0.7.14).
- Much faster library and emulator lookups, colour themes and a theme picker (0.7.16, 0.7.18).
- Windows Firewall rule handling that reports Windows' real answer and accepts a rule made by hand (0.7.17, 0.7.19,
  0.7.20).
- Steam and Epic games in the library; a clear keep-or-delete choice for saves on uninstall (0.7.21).
- Reaching friends without Tailscale (IPv6, a shared-server setup script, "How friends reach me") (0.7.22).
- The full scan adds the folders that hold your games (0.7.23); separate Settings and Preferences pages (0.7.24);
  one look for form controls in every theme (0.7.25).
- Open-source release files: MIT licence, privacy policy, security policy, third-party notes, code-signing policy.

## 0.7.0 to 0.7.5 - 2026-10-07

- 0.7.0: the first Windows release: zip build, PowerShell installer and release workflow.
- 0.7.1: hover quick play, display and monitor choice, force quit.
- 0.7.2: the in-game overlay with keyboard and controller shortcuts.
- 0.7.3: fixes from a full audit; the doctor asks about the save folders he made on uninstall.
- 0.7.4: a second hardening round and the `lp install` command.
- 0.7.5: timed, renewed router mapping; a firewall rule tied to the exe; the installer checks signatures.

## Before 0.7.0

- 2026-10-06 and 2026-10-07: the launcher, the self-hosted lobby and relay server and the owned emulator shell
  (Proposal 0002, phases 1 to 4); relay mode by default with consent for direct play; the Home page, menus, doctor's
  office, TV-style Console mode, controllers, saves, covers, problem reports, router opening and the shared-server
  fallback.
- March 2026: the research track: the Dolphin memory probe, memory discovery and RAM targeting for Mario Party 4,
  and the runtime, adapter and game-pack specifications.

[0.7.50]: https://github.com/Alpallyoop/legacy-player/releases
[0.7.49]: https://github.com/Alpallyoop/legacy-player/releases
[0.7.47]: https://github.com/Alpallyoop/legacy-player/releases
