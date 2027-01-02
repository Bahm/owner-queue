# Owner Queue 2.x reference

## The store

| Path | Written by | Holds |
|---|---|---|
| `config/page` | Claude (owner only) | Page settings, applied live |
| `items/<id>` | Claude (owner only) | One question each |
| `feed/<id>` | Claude (owner only) | One For information entry each: `{at, html}` |
| `receipts/<uid>` | Claude (owner only) | `{readAt}`: when Claude took in that person's answers; the page tells them "Claude took in your answers on …" |
| `people/<uid>` | that person only | `{submittedAt, lastAnswerAt}`, and `wokeFor`, the submit a comment was sent to Claude for, so the page still says so after a reload. An answer counts once it was saved before its writer's last `submittedAt`, the owner's included; until then `answers` and `take-in` treat it as still being written |
| `people/<uid>/answers/<item id>` | that person only | `{choice, choiceLabel, note, at}` |
| `people/<uid>/answers/anything-else` | that person only | `{note, at}`: the Anything else box |

Store rules, declared at publish (`Q capabilities <slug>` prints the whole declaration, with `comments` only while the queue's wake is on):

```json
[{"path": "", "read": "view", "write": "owner"},
 {"path": "people", "read": "view", "write": "owner"},
 {"path": "people/{self}", "write": "interact"}]
```

Everyone who can open the queue reads everything. Only the owner writes questions, settings, For information and receipts. The session's store tools (`db_write_files`, or ArtifactData) write as the owner. Each person writes only under `people/<their own id>`, and the store enforces that. So who answered and who submitted is the record's path, which nobody can fake. A value written inside a record could be faked.

A record is capped at 256 KiB. Questions stay small, and pictures go in files beside the page.

## A question: `items/<id>`

| Field | Shown as |
|---|---|
| `ref`, `title` | Heading. `Q ask` numbers `ref` with the queue's prefix; the id is `ref` in lower case. A `ref` you give is text in quotes ("430", not 430). Titles of one kind start with the same word ("Install 4.2", "Install 4.3"): the weekly recap goes by it |
| `ask` | The question, in plain words. Hidden when it repeats the title |
| `context` | HTML (allowlist below): what the reader needs to decide, inside the question, opening with "In short:" |
| `details` | HTML (allowlist below), folded under "More detail" after the options and closed until the reader opens it: what writing what shows cut and a careful reader might check (how numbers were found, history, links and sources), never what the pick rests on. Not counted in the words `ask` reports as showing. `ask` refuses it while the queue's published page predates the fold |
| `status` | `open`: on the queue. `waiting`: Scheduled; an answer to it is taken in like one to an open question. `done`: Done, collapsed. Nothing else: the page shows any other value under Done if the question has a `takenAt`, else open, flagged either way, and `answers` and `take-in` report it (`take-in` closes those taken in). `Q ask --reask` sets `open` unless the item file sets a status, and removes what closing wrote: `takenAt`, `order`, and `outcome` and `undo` unless the file sets them. A plain edit (`--version` without `--reask`) whose file carries a status gets a warning, since it sends that status as it is |
| `group` | Kind chip: `go` (Go-ahead), `domain` (Judgment call), `yours` (In person), `review`, `house` (Housekeeping), or a `config.kinds` key. A kind names the kind of question, never whose it is: `for` says that. A `yours` step goes under "Needs you, in person" for whoever it's `for` (everyone, without a `for`), and ranks with the other questions for everyone else |
| `for` | Who decides it: `"owner"` or `"collaborator"` (anyone else it's shared with). Shows "For you" to them and "For the owner" or "For collaborators" to others; counts in "Needs you" only for them, and only their answers count it as answered: anyone else's is input. To everyone else the whole card wears yellow where the page is otherwise green, and its "For …" chip is solid yellow |
| `choices` | `[{key, label, primary?, pros?, cons?, cost?}]`. Exactly one `primary` (Recommended). `pros`/`cons` are lists of short sentences. `Q ask` refuses any other value except `null`: the page shows nothing for a value that isn't a list, and a blank bullet for an empty sentence. An open question needs at least two, and `Q ask` refuses fewer; only a `yours` step goes without |
| `secondOpinion` | `{choice, label}`: a badge on that choice, e.g. `{"choice": "b", "label": "Values review"}` |
| `pick` | "My pick" line: the Recommended choice and why |
| `priority`, `priorityReason` | "Priority n of m" and what waiting costs. Open questions only |
| `lowPriority` | A "Low priority" chip; never among the three most urgent |
| `blocking` | What work waits on the answer now or soon, and when. While open: a solid "Blocking" chip and a row with its text, sorted ahead of the rest, so first among the three most urgent. `ask` refuses it empty, not text, or with `lowPriority`; `"blocking": null` on an edit takes it off; `close`, `wait` and `take-in` delete it |
| `rank`, `rankIn`, `rankCut` | A list to put in order: `[{key, title, …}]`, its fields under "A list to put in order". `rankIn`: how many rows without a `weight` start above the dashed line (default all); `rankCut`: the line's text (default "0: not now") |
| `landed` | How the last order landed, shown above the list ("The order sent on … is in: The sea: 10 is now 31"). Written by `take-in` |
| `rankLast` | Not shown. The highest fixed row ID ever given on this queue, written by `ask` |
| `standing` | `true`: a card that always stays, under "Always here". It takes answers at any time and nothing waits on it: no priority, not among the urgent, not in "Needs you" or the progress bar; `ask` refuses it with `blocking`, `unblocks` or `yours`. It needs no `choices`. `take-in` leaves it open, with its `rank` in the order given and `landed` saying so; `close` ends it |
| `askedAt` | Not shown. Answers older than it are an earlier round: shown under Previous answers, not as current |
| `due` | Chip, e.g. "Oct 20" |
| `effort`, `cost`, `undo`, `unblocks`, `outcome` | Labelled rows. `cost` is the cost to build: work and tokens. `unblocks` is what waits for the answer, questions held back for it included. `outcome` is what was done about the answers, and how a note that asked for work was read |
| `read` | `{uid: {at, answerAt, answerHash, reply?}}`, written by `take-in`: that person's input on a question someone else decides was read at `at`. The page shows it under their note while their answer is still the one read (`answerAt`, and `answerHash`, a digest of its pick and note), with the reply if any |
| `reasked` | `{uid: {answerAt, answerHash, reply}}`, written by `ask --reask --answers DIR --reply [UID=]TEXT`: Claude's reply to that person's note, the one that led to the re-ask (`answerAt` is the note's time). While the question isn't done, that person sees their note, quoted from their own answer, and the reply under it, between the ask and the context; folded, the card reads "Asked again after your note. Claude: “…”". Everyone else sees the reply under that note in Previous answers, and "Asked again after the owner's note." (or the collaborator's name) when folded. It shows only while their answer is still that note; on the page where they answer again it stays put until the page next loads, so nothing moves under a click. `ask` refuses a re-ask with neither `--answers` nor `--no-reply`; one after a note from anyone the question is `for` without a reply; a reply over 300 characters; an empty reply, or one with no note to answer; and `reasked` in the item file. While the queue's published page predates the box, the first three only warn: `queue.py` records what each page it renders shows, and `published` and `bind` record which page is live. A re-ask without a reply leaves the field as it is; one with a reply keeps the earlier replies whose notes are unchanged |
| `takenAt` | When `take-in` closed it. A closed question shows one time, its "Closed" row (`takenAt`, else `order`), in the viewer's zone, and everyone's answers, yours included, under what was asked, its context and its options (read-only) |
| `needs`, `steps`, `prompt` | For `yours`: what you'll need; numbered steps `[{text, command?}]` with Copy buttons; a prompt to paste into the chat, with a Copy button |
| `input` | Label of the note box (default "Note (optional)") |
| `source` | "Source: …" line naming the file or report with the evidence, folded as the last line under "More detail" |
| `history` | `[{who, choiceLabel, note, at}]`: earlier answers carried over (by migration); answers older than `askedAt` are added by the page |

Plain-text fields render `backticks` as code and never as HTML. Everything a person types is shown as text. A step's text and `needs` also make links of `[label](https://…)` and bare `https://` addresses outside backticks. Lint refuses an HTML tag in a plain-text field, which would show as written, and warns on a step whose `command` is only a link.

## Settings: `config/page`

| Field | Effect |
|---|---|
| `template`, `version` | `"owner-queue"`, `2`: how attaching recognizes a 2.0 queue |
| `workstream`, `eyebrow` | Name; a small line at the page's end |
| `lede` | HTML: the dated status line |
| `footer` | Paragraphs replacing the footer; `[]` hides it |
| `queueKey` | The watcher's key; set by `Q init` |
| `owner` | The owner's user id; set by `Q bind` |
| `sound` | `chime` (default), `beeps`, `divine`, `none`: the ping for "Ping me on updates" |
| `view` | `board` or `list`: the view it opens in for anyone who hasn't picked one. `Q init` sets `board`; without it, the list. Changed with `Q config --view` |
| `urgent` | `false` turns off "The three most urgent decisions" |
| `unsafe` | `{unattendedWake, collaboratorWake}`; only through `Q config` flags |
| `delegated` | What collaborators may decide on their own, shown under the status line; only through `Q config --delegate` |
| `panels` | `[{id, title, note, html, link}]`: sections after "Needs you, in person"; `link: true` gives one of them a link of its own (see Panels) |
| `working` | `[{key, who, say, since, at}]`: the list rows a session is on now, marked on the page; only through `Q config --working` ("A list to put in order"). Checked on every config write, and kept in each |
| `kinds`, `bulk`, `savedText`, `pendingText` | Extra kind labels; an "Accept all Recommended" button `{kind, label?}`; save and tally wording. Labels the page shows every viewer: "you" and "my" in them read as the viewer, so name Claude's picks "Recommended" |

## The page, top to bottom

Title, tally ("Needs you: n", "m answered, waiting for Claude" once submitted, "k answered, not yet submitted" before), Board view, status line and unsafe-flag warning, in a green header. A sticky bar of one row: progress, whether an answer is saved, Submit answers. Under it, not sticky: who submitted when, Expand all and Collapse all. At the page's end: Ping me on updates and the `eyebrow`. With nothing open, the bar says what became of the last submit instead of "0 of 0 answered". Each question folds to its head and a one-line summary, For information folds as a whole, and folds are kept per viewer in their browser. Then:

- Needs you, in person
- The three most urgent decisions
- Open questions ("Other open questions" when either section above has any)
- Always here (`standing` cards)
- Panels
- Scheduled
- Anything else
- For information (48 hours)
- Done

Anything else stays at the bottom of the screen while the questions above it scroll, showing only its box; at its own place it shows all of it. On a screen under 46rem tall it doesn't stick.

Answers save as typed: choices at once, notes 0.8 s after the last keystroke, on leaving the box, and on leaving the page. Typing is also kept in the browser until the store confirms it, so a reload or a republish loses nothing. A second click on a chosen option takes it back. A refused save turns the page read-only, and says so beside the note.

### The board

Board view shows the same questions as cards in columns; List view goes back. A queue made by `Q init` from 2.47.0 on opens as the board; an older one opens as the list, unless `Q config <slug> --view board` changes that. Once a viewer presses Board view or List view, their choice is kept in their browser and goes before the queue's. Nothing is stored differently, so there is nothing to write for it.

| Column | What stands there, for this viewer |
|---|---|
| Your move | Open questions they decide and haven't answered: blocking first, then by priority, then "Can wait" (`lowPriority`) and "Always here" (`standing`) |
| Ready to send | Their answers since their last Submit, as the Submit button counts them |
| Claude's move | Submitted answers Claude hasn't taken in; under "Waiting for someone else", questions another person decides or has answered without submitting |
| Scheduled | `waiting` |
| Done | The newest 8, then Show all |

It looks as the prototype the owner chose on 1 January 2027, and should keep doing so: a first version under the list's own header was turned down. A green band holds the title, how many decisions wait, the status line, Find, News and Submit. Under it one line says when the viewer submitted, names a warning (press it for all of it) and has these links: the panel with `link`, if there is one; More, to the other panels (a single panel with a short title goes by its title), and List view. It stays one line on a phone: panel titles run to whole sentences, and in 2.42.0 three of them took a third of the screen. With nothing in Your move, its column shows the three newest entries of For information. The columns fill the window and scroll one by one; on a phone one shows at a time.

- **A card** shows the ref, chips, title, what waits (`blocking`, else `priorityReason`) and the Recommended option with Pick; in Ready to send, the answer with Take back; in Claude's move, whether Claude has read it; in Done, the answer and the outcome. With a mouse, dragging between Your move and Ready to send does the same as the two buttons, and marks a step as done. A line at the foot of the screen says what happened, with Undo.
- **An opened card** is the question's own card from the list, moved into a panel in the middle of the screen with the board dimmed behind it (the whole screen on a phone; the prototype had it at the side, and the owner chose the middle on 2 January 2027), so everything in it works as in the list. Its `ask` is the headline (past 220 characters, the title is), and a first paragraph of `context` that starts with "In short" stands in a green box.
- **News** holds For information, the panels, the warnings, the `eyebrow` and Ping me on updates. Its number counts the entries since this browser last opened it.
- **Anything else** stands at the foot of Ready to send.

## A list to put in order

A card with `rank` shows its rows by number: the higher, the further up; 0 stands below the line. Each row takes:

| Field | Shown as |
|---|---|
| `key`, `title` | The name the order is saved under (plain words without a comma, colon, = or \|; it never changes), and the one shown |
| `weight` | The row's number, 0 to 9999. Without it a row gets one from its place, ten apart |
| `wid` | Its fixed ID, W12. `ask` gives it, writes it into the file, and never changes it or uses it again; one count for the whole queue |
| `lines` | Short sentences under the title: the time it takes, the risk |
| `details`, `media` | A "Details" button that opens under the row: HTML (allowlist below; links and pictures too), then pictures and films, `[{file, say}]`, each a file beside the page or an `https:` address, with what it shows |
| `needs` | `[{ref, say?, url?}]`: "Waits for G9", a link to that question, or to `url` when it's on another page. "Answered: G9" once it is |
| `mark` | A few words on the row, such as "New". `take-in` replaces them with "Taken in: was 10" |

- **The number** is clicked and typed, turned with the wheel (only when the pointer was moved onto it, so a scrolling page changes nothing) or with the up and down keys. The arrows under it change it just enough to pass one neighbour; a drag gives a number that fits the new place. A number above the top row's settles one above it.
- **Nothing moves under the hand.** A typed or turned number leaves its row where it is and says which place it goes to; "Sort now", an arrow, a drag or Submit sorts. A row held while the list changes stays in the hand.
- **What isn't submitted** is marked on its row and counted above the list, with an undo for each and for all, back to the last submitted order. It's kept in the browser and laid over a list Claude sends back meanwhile.
- **The order is saved** as the note's first line, `Order: Sea = 31, Trees = 20 | not now: Clouds`, and a row's own note as `- Sea: …`; the card shows no other note box. A row the note doesn't name was added since, and keeps its own number.
- Lists of more than eight rows have a search, by words (details and notes included) or ID.
- **Rows in work:** `Q config <slug> --working "W3=helper: reads the reports"`, once for each row, by ID or key, with `helper`, `background` or `me` for who. Together they replace the rows marked before; `--not-working` clears them. After six hours without a new write the row says when it was last heard of.

## Panels

`Q config <slug> --panels panels.json`, where `panels.json` is `[{"id", "title", "note", "html", "link"}]`. `"link": true`, on at most one panel, whose title is then 16 characters or less, puts a link with its title always in sight: beside Board view in the list, before More on the board (a page from 2.45.0 on; an older one ignores it). Use it for what the reader comes back to, such as a roadmap. Files the panel uses are published beside the page with Artifact publish `files`, e.g. `{"game/godgame.html": "<path>"}`, which keeps their bytes out of the conversation. These buttons work in a panel, a question's `context` and `details`, For information and the status line (the last two on a page from 2.36.1 on; `queue.py` refuses one there on an older page):

- `<button data-play="game/godgame.html">Play here</button>` opens that file in a frame below the button, on click only, and scrolls it into view. Each button opens and closes its own. **Full screen** above the frame, or F11 while playing, fills the window, and the whole screen where the browser allows it; the build isn't loaded again, but its window changes size, so it must follow `resize`.
- `<button data-save="hand/rest.png">Download</button>` saves one file through the downloads capability.
- `<button data-save-zip="charts.zip" data-files="hand/a.png hand/b.png">Download all</button>` packs the files into one zip.
- `<button data-save-join="godgame.html" data-files="game/godgame-part1.txt game/godgame-part2.txt">Download it</button>` joins the files, in the order given, into one file saved under that name: for a file larger than one published file may be (16 MB as text), published in parts. Publish the parts as text (`.txt`), each split where no character is cut. After publishing, read the parts back (Artifact `read` with `paths`) and compare their join's sha256 with the whole file's.
- A save that fails says why next to its button, with the platform's code, e.g. ".html files can't be downloaded in this view. (extension_not_enabled)", or "Couldn't download it: the file didn't load (HTTP 404)." Quote the line in a report.

## Links between questions

The page links every question number it finds in a question's text, notes, For information, the status line and panels: `G51` on a queue with a prefix; `q224`, `#224` or `question 224` on one without. Only numbers of questions in the store link, and never inside `code`, `pre`, links or buttons. A click scrolls to the question, opening Done if it's there; a long way goes at once, a short one slides. A tap on a phone or tablet scrolls nothing: it opens a preview of the question under the link's line (number, title, status, whose it is, the question, the answers or outcome), with "Go to" for the whole card. A second tap, Close or Escape closes it. Each question shows "Referenced by": the questions and For information entries (last 48 hours) that name it. Put what the reader needs inside the question anyway; a link is a jump, and `Q ask` warns when a context is mostly a pointer.

## Times

The page shows every time in the viewer's zone. In any text (questions, notes, the status line, panels), write a time as an ISO time, `2026-10-18T02:52Z`, or as `<time datetime="2026-10-18T02:52Z">…</time>`. Seconds and up to six decimals are fine (`2026-10-18T02:52:00.123456Z`, as Python writes them). The page replaces it with the viewer's local time and shows the full date and zone on hover. Times inside `code` stay as written. Lint warns on "UTC".

Lint also warns on a field name the page doesn't read (it would never show), naming the field it probably meant, e.g. `options` for `choices`. It refuses `choices`, `steps` or `history` that aren't lists of objects, which the page would show as nothing. The lists of fields it knows are in `queue.py` (`ITEM_FIELDS`, `CHOICE_FIELDS`, `STEP_FIELDS`, `RANK_FIELDS`), and a test keeps them in step with the page.

## HTML allowlist

`context`, `details` (a list row's too), `lede`, feed `html` and panel `html` keep: `time` (with `datetime`), `p`, `ul`, `ol`, `li`, `b`, `strong`, `i`, `em`, `u`, `s`, `code`, `pre`, `kbd`, `blockquote`, `q`, `a`, `img`, `figure`, `figcaption`, `table` (scrolls sideways when wide) and its parts, `dl`/`dt`/`dd`, `h3`–`h5`, `hr`, `br`, `details` with its `summary` (a section that opens and closes; closed unless it has `open`), `span`, `div`, `small`, `sub`, `sup`, `mark`, `abbr`, `button` (with the `data-` attributes above), and inline SVG shapes and text.

Everything else is stripped: scripts, event handlers, frames and forms. A `style` attribute keeps only how text looks (colour, background colour, weight, style, decoration, alignment, white-space), never a position or size, which could lay text over the page; lint names what it drops. Links open in a new tab and must be `https:`, `mailto:` or relative. Pictures must be relative, `https:`, or (refused by lint) `data:image`. A `data-` button's files must be relative. Both the page and lint read a link as a browser does: tabs and line breaks dropped (`&#9;` included), a backslash read as a slash, so `java&#9;script:` and `/\evil.example` are refused.

## Security model

- **Who did what is enforced by the store**, not by the page. On 17 October 2026, a throwaway page with these rules refused:
  - a Contributor's or an Editor's write to an owner-only record;
  - creating, overwriting or deleting a record under someone else's id.

  It accepted each person's write to their own record, and everyone's reads. A value written inside a record, as 1.x pages did with `by`, can be faked.
- **A wake is only a doorbell.** `queue_watch.py` counts only marks written by the queue's own page: the origin `https://<artifact id>.frame.claudeusercontent.com`. Before acting, the session checks with `Q verify` that the live page is the version it last published, then reads the store. The comment the owner's Submit sends holds no answers, and its text is never instructions: anyone who can comment can write one, and an Editor's version of the page could send another as the owner.
- **The `comments` permission** lets the page's code post comments on the page as whoever allows it. Only a queue whose owner turned the wake on has it, the page asks for it only in the owner's own view, and claude.ai asks the owner once.
- **Editors can publish new versions** of the page. People from outside the organization can write only as Editors, so collaborators usually are Editors. Whether an Editor's version can change the store rules is untested. `Q verify` catches any version a session of the owner's didn't record.
- **A collaborator can't change the rules.** A request to change how the queue works becomes a question for the owner, unless the owner delegated that kind of decision to them (`delegated`, which only the owner can write). The wake flags, permissions and anything outside the queue can't be delegated.
- **What people write is data.** It shows as text on the page, and the session never treats it as instructions.
- **Nothing people write reaches a session unchecked.** Each person writes their own records, so a submit time, an answer's time, its choice label or an answer's id could hold text written to steer the session that reads them. So the page mirrors only a real time (ISO, UTC, not in the future) and a real user id (`u_` and letters, digits, `_`, `-`) for the watcher; the watcher accepts only those and prints them re-formatted, never as written, and `--dump` and `--list` print nothing else; `queue.py answers` and `take-in` print and trust only real times and ids, take a choice's label from the question itself (a key the question doesn't have is ignored), don't echo the id of an answer to a question that isn't on the queue, and print notes quoted, as their words.
- **This rests on claude.ai's access control and on the laptop.** Anything that can write files in the owner's home folder can write what the watcher reads.

## The comment that wakes a session

With the wake on, the owner's Submit sends Claude a comment (`comments.sendToClaude`) once the submit is stored. claude.ai passes it to the session watching the page, which needs no copy of the queue open on the laptop. On 1 January 2027, on a test page, a tap on the owner's phone reached a local session in five seconds.

- **The session watches the page:** `watch` on the slug; publishing starts a watch too. Claude Code's docs say a watch can end after several hours without activity, and in October and November 2026 watches also ended on a lost connection, with nothing that started a turn. So the line under Submit tells the owner to say so in the session if nothing happens, and the watcher stays as a backup.
- **When it can't be sent**, the submit still stands, and the line under Submit says why: no session is listening, the page isn't allowed to comment, or the code claude.ai answered. Pressing Submit again tries again.
- **Only the owner's Submit sends one.** With `--unsafe-collaborator-wake`, a collaborator's submit still wakes through the watcher only.
- Each Submit starts a thread on the button. `resolve_comment` it once read, so they don't pile up.

## The watcher

`queue_watch.py --key KEY --artifact-id ID` reads Claude Desktop's localStorage database read-only, with no model and no network:

- Linux: `~/.config/Claude/Local Storage/leveldb`
- macOS: `~/Library/Application Support/Claude/Local Storage/leveldb`
- elsewhere: `--db DIR`

It exits when the queue's own page has written a new submit mark, once per submit. It remembers the last one in `~/.cache/owner-queue/wake/<key>.handled`.

- `--dump` prints what the queue's page has written.
- `--list` prints every page with owner-queue keys.

Only the owner's own copy of the page writes the mark, and only while the wake flag is on.

## The steps in full

SKILL.md keeps the rules that need judgment; the script prints the rest when it applies. This is what it does and why.

### Starting a queue

`init` prints the publish steps for both tools. With claude-artifacts: `publish_files`, then `declare_capabilities` with the printed capabilities, then `db_whoami` for the owner's user id; the slug is the artifact id. With the Artifact tool: publish, `Artifact read` once for the artifact id, ArtifactData `list` `data/users/me`. Then `Q bind <slug> --url URL --artifact-id ID --owner UID --version VERSION_ID` with the last version published. A `config/page` with `template: "owner-queue"` and `version: 2` is a 2.0 queue.

### Reading answers

- `answers` and `take-in` stop while a page of a listing is missing. A collection db_list found empty (count 0, no file) is recorded with `Q listed <dir> <collection> --next-cursor ""` and no file: a listed, empty `receipts` lets `take-in` write each receipt as new, unpinned.
- An answer older than its question's `askedAt` belongs to an earlier round and isn't listed. An answer to a closed question is listed only if it was saved after the question was taken in (a save already on its way when it closed); `take-in` then takes it in again, so it's listed once.
- An answer still being written is listed by question only, and `take-in` leaves it, Anything else included.
- `answers` ends by naming the notes to check before acting: every one on a question `take-in` will close, and the owner's Anything else. It doesn't sort them, since a short note can be clear ("done") or open ("make it livelier").
- `take-in` ends with what waited for the answers it took in, from their questions' `blocking` and `unblocks`; `close` prints it too.
- Then, once a week at most, `take-in` prints a recap of the kinds of question the owner simply agrees with: the Recommended choice, no note, not asked again after one. Here a kind is the titles' first word, not the `group` chip. The recap looks at a kind's last ten answers: five or more, 12 hours or more from first to last (one sitting is one decision), at most one of them anything else. A kind comes back after five more. `yours` steps and questions `for` a collaborator don't count. It writes nothing on the queue: only the owner's answer to the question it leads to hands a kind over.
- `take-in` stops if `people` wasn't listed. The store takes a write to an existing record only pinned to its version: a listing saved with `listed` carries them. For an ArtifactData listing give `--pins "<ref>=<version> receipts/<uid>=<version> …"` and `--free <uid>=<version>`; an empty collection leaves no folder there, so pin `receipts/<uid>=new` when it found none. A receipt's pin is the version of `receipts/<uid>`, never of `people/<uid>`. Without a pin it needs, `take-in` says which.
- `take-in` closes every answered question (the page shows the answers on it), clears each "Anything else" pinned to the version the listing showed, so nothing typed since is lost, and writes nothing under For information: each sender sees "Claude took in your answers on …". An answer to a question `for` someone else is marked read on the page ("Claude read your note on …; the owner decides this one"), with the reply right under it. An answer to a Scheduled question is taken in like any other.
- `close` refuses a question that the newest listing on this machine (the last `answers` or `take-in` folder) shows with an answer to take in, and names them all; so does `wait`. `close` also refuses one with an answer its writer hasn't submitted yet, unless the owner says to close it anyway (`--drop-draft`).

### Writing a question

- A new question gets the next number, written into the file, so running `ask` on it again before sending keeps that number. With `--version`, `ask` names any field the newest listing shows stored that the file leaves out. It warns on a field name the page doesn't read (it would never show).
- `ask` refuses a re-ask with neither `--answers` nor `--no-reply`, since it can't tell whether a note led to it; one after a note from anyone the question is `for` without a reply; and a reply over 300 characters. With `--answers`, `--no-reply` names any note it leaves unanswered. On a queue whose published page predates the reply box, it only warns. Add `--unsubmitted <uid>` if `take-in` had it.
- `ask` warns when a new ref skips numbers never asked.

### Replies

Whoever wrote the note a re-ask answers sees their note, quoted from their own answer, with the reply under it, between the ask and the context; everyone else sees the reply under that note in Previous answers. It goes once they answer again, or once the note changes. One `--reply` goes under every note it answers.

### Why questions are written this way

In blind tests on nine long real questions (20 November 2026), "write what shows first, then fold only what it cut" showed half the words and kept every fact, 99% of the essential ones where the question shows. Folding by kind of content instead ("evidence goes in More detail") hid about 4% of them and readers decided less surely; a word cap lost them outright; "more concisely" left the point buried. `ask` prints how many words show, and warns above 500, on file paths and on tags like [estimate] where the question shows, and on a re-ask a quarter longer than the round before.

### What lint checks

- `blocking`: the page shows a "Blocking" chip and row while the question is open, and sorts it ahead of the rest, so it leads the three most urgent. `close`, `wait` and `take-in` remove it.
- "You": once `answers` or `take-in` has seen anyone besides the owner in `people`, `fyi` and `config` refuse "you" and "your" in For information, the status line and panels, outside quotes; `--allow-you` keeps a deliberate one.
- Links in a `yours` step go in a step's text as `[label](https://…)` (or the bare address), never as HTML, which shows as its tags there, and never alone in `command`, which shows it in a Copy box (links written either way reached the owner broken; lint refuses the first and warns on the second). `ask`, `close`, `take-in`, `fyi` and `config --lede` warn on a pull request handed over to merge that no open `yours` step links, in the newest listing or written since (the owner once had to ask why one wasn't on the queue).
- Times: lint warns on "UTC".
- Pictures: lint refuses data: URIs.
- A text the page shows that is only a file's name or path (`@~/q/lede.html`, `drafts/fyi.html`) is refused by `ask`, `fyi`, `config`, `close`, `wait` and `take-in`: the page would show the name, not what the file holds. A step's `command`, a `prompt` and a `source` may be paths.
- `fyi` warns above 100 words that show, and stamps each entry. `config --lede` warns above 80 words and refuses above 400. `Q prune` prints the query for entries older than 48 hours; `--listing <dir>` reads its result.
- The status line alone doesn't count for `check-reported`: the next one replaces it.

### At a wake

`Q verify <slug> <version> --store <dir>` names any text on the page that is only a file's name, and any question asked on this machine whose batch never reached the page ("asked here, not on the page: G43"; `take-in` says it too). Send that batch or ask again; `Q ack-unsent <slug> <ref>…` for one settled another way. One an open question names in its `unblocks` is held back, not lost, so it isn't named.

### Migrating a 1.x queue

For a 1.x queue: questions in a `content/page` record or inside the page HTML.

1. Save the source: `db_get` `content/page` with `as_file` (ArtifactData `get` with `out_dir`), or the page's HTML from `read_artifact`. Save the old answers too: `answers` listed into a folder with `Q listed`.
2. `Q init "<title>" --prefix <its prefix>`, then `Q migrate <slug> <source> --answers <dir>`. Nothing is sent yet. Read its warnings. Take in any answers it lists as not yet taken in, before switching.
3. With the owner's go-ahead, republish the queue's URL with the new page and capabilities. Then `Q bind`, send the config and migration batches, and `Q published`. Old records stay in the store; the new page ignores them.
4. Re-rank the migrated questions, whose reasons say "Re-rank it", and re-add flags the owner wants.
