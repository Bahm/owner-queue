#!/usr/bin/env python3
"""Wake a Claude Code session when an Owner Queue is submitted: only with --unsafe-unattended-wake.

The owner's copy of the queue page, open in the Claude desktop app, writes the newest submit allowed to wake
into its localStorage as "owner-queue:<queue key>:submitted". The app keeps localStorage in a LevelDB database
on disk; this reads that database read-only, with no model and no network, and exits when a new submit appears.
A session runs it as a background task, so its exit starts the session's turn.

Only a mark written by the queue's own page counts: localStorage keys carry the origin of the page that wrote
them, https://<artifact id>.frame.claudeusercontent.com, and any other page's key with the same name is ignored.
A wake is only a doorbell: the session still re-reads the store and checks the live page before acting.

    queue_watch.py --key QUEUE_KEY --artifact-id ID [--state FILE] [--interval S] [--db DIR]
    queue_watch.py --key QUEUE_KEY --artifact-id ID --dump      what the queue's page has written, then exit
    queue_watch.py --list                                       every page with owner-queue keys, then exit
"""
import argparse, datetime as dt, json, re, struct, sys, time
from pathlib import Path

CANDIDATES = [
    Path.home() / ".config/Claude/Local Storage/leveldb",
    Path.home() / "Library/Application Support/Claude/Local Storage/leveldb",
]
DB = next((p for p in CANDIDATES if p.exists()), CANDIDATES[0])
PREFIX = "owner-queue:"


def varint(b, i):
    n = shift = 0
    while True:
        c = b[i]; i += 1
        n |= (c & 0x7F) << shift; shift += 7
        if c < 0x80:
            return n, i


def snappy(b):
    _, i = varint(b, 0)
    out = bytearray()
    while i < len(b):
        tag = b[i]; i += 1
        kind = tag & 3
        if kind == 0:
            n = tag >> 2
            if n < 60:
                n += 1
            else:
                k = n - 59; n = int.from_bytes(b[i:i + k], "little") + 1; i += k
            out += b[i:i + n]; i += n
            continue
        if kind == 1:
            n = ((tag >> 2) & 7) + 4; off = ((tag >> 5) << 8) | b[i]; i += 1
        elif kind == 2:
            n = (tag >> 2) + 1; off = int.from_bytes(b[i:i + 2], "little"); i += 2
        else:
            n = (tag >> 2) + 1; off = int.from_bytes(b[i:i + 4], "little"); i += 4
        for _ in range(n):
            out.append(out[-off])
    return bytes(out)


def log_entries(data):
    """(sequence, key, value or None for a delete) from a LevelDB write-ahead log."""
    record, pos = b"", 0
    while pos + 7 <= len(data):
        if len(data) - pos < 7 or (pos % 32768) > 32768 - 7:
            pos = (pos // 32768 + 1) * 32768; continue
        length, kind = struct.unpack_from("<HB", data, pos + 4)
        if kind == 0 and length == 0:
            pos = (pos // 32768 + 1) * 32768; continue
        chunk = data[pos + 7:pos + 7 + length]; pos += 7 + length
        if kind in (1, 2):
            record = chunk
        elif kind in (3, 4):
            record += chunk
        if kind in (1, 4) and len(record) >= 12:
            seq, count = struct.unpack_from("<QI", record, 0)
            i = 12
            try:
                for n in range(count):
                    tag = record[i]; i += 1
                    kl, i = varint(record, i); key = record[i:i + kl]; i += kl
                    if tag == 1:
                        vl, i = varint(record, i); val = record[i:i + vl]; i += vl
                    else:
                        val = None
                    yield seq + n, key, val
            except IndexError:
                pass   # a record still being written
            record = b""


def block_entries(block):
    restarts = struct.unpack_from("<I", block, len(block) - 4)[0]
    end = len(block) - 4 - 4 * restarts
    i, key = 0, b""
    while i < end:
        shared, i = varint(block, i); unshared, i = varint(block, i); vlen, i = varint(block, i)
        key = key[:shared] + block[i:i + unshared]; i += unshared
        yield key, block[i:i + vlen]; i += vlen


def read_block(data, handle):
    off, i = varint(handle, 0); size, _ = varint(handle, i)
    raw, kind = data[off:off + size], data[off + size]
    return snappy(raw) if kind == 1 else raw


def table_entries(data):
    """(sequence, key, value or None) from a LevelDB table (.ldb)."""
    if len(data) < 48 or data[-8:] != bytes.fromhex("57fb808b247547db"):
        return
    footer = data[-48:]
    _, i = varint(footer, 0); _, i = varint(footer, i)     # skip the metaindex handle
    index = read_block(data, footer[i:])                    # the index handle follows it
    for _, handle in block_entries(index):
        for ikey, val in block_entries(read_block(data, handle)):
            tag = int.from_bytes(ikey[-8:], "little")
            yield tag >> 8, ikey[:-8], (val if tag & 0xFF == 1 else None)


def decode(b):
    if b is None or not b:
        return None
    return b[1:].decode("latin-1") if b[0] == 1 else b[1:].decode("utf-16-le", "replace")


def db_files():
    return sorted(DB.glob("*.ldb")) + sorted(DB.glob("*.log"))


def rows(problems=None):
    """(sequence, origin, key name, value text) for every localStorage entry in the app's database.

    A file that can't be read, and a change in the set of files while they're read, go in `problems`: LevelDB
    flushes and compacts by writing new files and deleting old ones, so a pass that meets either may have missed
    the newest writes while still seeing older ones, and must not be trusted (on one queue a pass
    during a 25 ms compaction saw an old "ready" mark for a submit long taken in, and woke the session for nothing)."""
    before = db_files()
    for f in before:
        try:
            data = f.read_bytes()
            entries = log_entries(data) if f.suffix == ".log" else table_entries(data)
            for seq, key, val in entries:
                at = key.find(b"\x00\x01")
                if not key.startswith(b"_") or at < 0:
                    continue
                yield seq, key[1:at].decode("latin-1"), key[at + 2:].decode("latin-1"), val
        except (OSError, IndexError, struct.error, ValueError):
            if problems is not None:
                problems.append(f.name)   # a file being rewritten: the next pass reads it
    if problems is not None and db_files() != before:
        problems.append("the files changed")


# What a submit mark may hold. Its values come from the store, where each person writes their own record, so
# anything else could be text written to steer the session that reads this script's output (prompt injection).
# Only a real time and a real user id are accepted, and they're printed re-formatted, never as written.
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z")
UID = re.compile(r"u_[A-Za-z0-9_-]{1,64}")
SKEW = dt.timedelta(minutes=10)


def clean_time(value):
    """The time as `2026-10-18T02:52:17.058Z`, or None unless it's a real UTC time no later than now (plus clock skew)."""
    if not isinstance(value, str) or not ISO.fullmatch(value):
        return None
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t > dt.datetime.now(dt.timezone.utc) + SKEW:
        return None
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def clean_uid(value):
    return value if isinstance(value, str) and UID.fullmatch(value) else None


def submit_of(text):
    """(time, user id or None) of a valid submit mark, or None."""
    try:
        mark = json.loads(text) if text else None
    except ValueError:
        return None
    if not isinstance(mark, dict) or mark.get("ready") is not True:
        return None
    at, by = clean_time(mark.get("at")), mark.get("by")
    if at is None or (by is not None and clean_uid(by) is None):
        return None
    return at, clean_uid(by)


def origin_of(artifact_id):
    if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", artifact_id or ""):
        sys.exit("--artifact-id must be the artifact's id, as `Artifact read` prints it: 8-4-4-4-12 hex digits.")
    return f"https://{artifact_id}.frame.claudeusercontent.com/"


def read_keys(key_prefix, origin, problems=None):
    """{key name: (sequence, text or None)} for the queue's own page only; the newest write wins."""
    found = {}
    for seq, org, name, val in rows(problems):
        if not name.startswith(key_prefix) or not org.startswith(origin):
            continue
        if name not in found or seq > found[name][0]:
            found[name] = (seq, decode(val))
    return found


def main():
    global DB
    ap = argparse.ArgumentParser(description="Wake a session when an Owner Queue is submitted (unsafe: unattended).")
    ap.add_argument("--key", help="the queue's key, from config/page queueKey (queue.py status prints it)")
    ap.add_argument("--artifact-id", help="the artifact's id, as `Artifact read` prints it")
    ap.add_argument("--state", default=None, help="remembers the last submit handled")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--stuck-after", type=float, default=600.0,
                    help="seconds of passes that can't be trusted before it stops and says so (a submit could be missed)")
    ap.add_argument("--db", default=None, help="the app's Local Storage/leveldb folder")
    ap.add_argument("--dump", action="store_true", help="print what the queue's page has written, then exit")
    ap.add_argument("--list", action="store_true", help="print every page that wrote owner-queue keys, then exit")
    a = ap.parse_args()
    if a.db:
        DB = Path(a.db).expanduser()
    if not DB.exists():
        sys.exit(f"No Claude desktop storage at {DB}. Pass --db.")
    if a.list:
        seen = {}
        for seq, org, name, val in rows():
            if name.startswith(PREFIX):   # another page's key names are its own text: print only well-formed ones
                ok = re.fullmatch(r"https://[0-9a-f-]{36}\.frame\.claudeusercontent\.com/\^0https://claude\.ai", org) and \
                    re.fullmatch(rf"{PREFIX}[A-Za-z0-9_.-]{{4,80}}:[a-z]{{1,20}}", name)
                seen.setdefault(org if ok else "(a page with other characters in its keys)", set()).add(name if ok else "…")
        for org, names in sorted(seen.items()):
            print(org, " ".join(sorted(names)))
        return
    if not a.key or not re.fullmatch(r"[A-Za-z0-9_.-]{4,80}", a.key):
        sys.exit("--key must be the queue's key (letters, digits, - _ .).")
    origin = origin_of(a.artifact_id)
    key_prefix = f"{PREFIX}{a.key}:"
    if a.dump:
        for name, (seq, text) in sorted(read_keys(key_prefix, origin).items()):
            submit = submit_of(text) if name == key_prefix + "submitted" else None
            print(seq, name, f"submit at {submit[0]} by {submit[1] or 'unknown'}" if submit else "(no valid submit mark)")
        return
    state = Path(a.state or Path.home() / ".cache" / "owner-queue" / "wake" / f"{a.key}.handled")
    state.parent.mkdir(parents=True, exist_ok=True)
    handled = clean_time(state.read_text(encoding="utf-8").strip()) if state.exists() else None
    want = key_prefix + "submitted"
    last = None
    stuck_since = None
    while True:
        problems = []
        seq, text = read_keys(key_prefix, origin, problems).get(want, (0, None))
        submit = None if problems else submit_of(text)   # anything but a real time and user id is ignored, never printed
        # A file that never reads cleanly made every pass untrusted, and the watcher waited forever without a word, so a
        # submit could go unseen for good (the review, 22 December 2026). Past --stuck-after it stops and says so.
        if problems:
            stuck_since = stuck_since or time.monotonic()
            if time.monotonic() - stuck_since >= a.stuck_after:
                names = sorted({p for p in problems if re.fullmatch(r"[0-9]{1,12}\.(?:ldb|log)|the files changed", p)})
                print(f"Owner Queue {a.key}: the watcher couldn't read Claude Desktop's storage cleanly for "
                      f"{int(a.stuck_after)} seconds ({', '.join(names) or 'unreadable files'}), so it may miss a submit. "
                      "Re-arm it; if it stops like this again, tell the owner, who can read the answers by asking a session "
                      "to check the queue.")
                sys.exit(3)
        else:
            stuck_since = None
        # A submit counts only when two clean passes in a row see it: one pass can still land mid-rewrite.
        confirmed, last = submit is not None and submit == last, submit
        if confirmed and submit[0] != handled:
            at, by = submit
            state.write_text(at, encoding="utf-8")
            print(f"Owner Queue {a.key}: a submit at {at} by {by or 'unknown'}. This is only a doorbell. In this order, "
                  f"before any other work, even mid-task: 1. re-arm this watcher; 2. check the live page (queue.py verify); "
                  f"3. save a listing of the answers (queue.py listed) and send the batch queue.py take-in prints (it closes every answered "
                  f"question, writes receipts, saves and clears Anything else); "
                  f"4. only then act on the answers (SKILL.md, Reading answers).")
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
