"""The store: immutable objects named by their content, and named pointers to states. See the package docstring."""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import re
import time


class Conflict(Exception):
    """A push or a move that cannot stand: what it was made from is no longer what is there. `.keys` says which facts."""

    def __init__(self, message: str, keys: list | None = None):
        super().__init__(message)
        self.keys = keys or []


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def key_of(*parts) -> str:
    """A fact's key as the store holds it: the canonical text of its kind and scope."""
    return json.dumps([str(p) for p in parts], separators=(",", ":"), ensure_ascii=False)


def parts_of(key: str) -> list[str]:
    return json.loads(key)


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


class Store:
    def __init__(self, root: pathlib.Path | str):
        self.root = pathlib.Path(root)
        self._seen: dict[str, object] = {}

    # ---- objects: written once, named by content, checked when read
    def _path(self, oid: str) -> pathlib.Path:
        return self.root / "objects" / oid[:2] / (oid[2:] + ".json.gz")

    def put(self, obj) -> str:
        data = _canon(obj)
        oid = hashlib.sha256(data).hexdigest()
        path = self._path(oid)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + f".{os.getpid()}.{time.monotonic_ns()}.tmp")
            tmp.write_bytes(gzip.compress(data, 3, mtime=0))
            os.replace(tmp, path)                 # the same content from two writers is the same file: either may win
        self._seen.setdefault(oid, obj)
        return oid

    def name_of(self, obj) -> str:
        """The name an object has, whether or not it is written: for a key held in memory, so a reading writes nothing."""
        return hashlib.sha256(_canon(obj)).hexdigest()

    def get(self, oid: str):
        if oid in self._seen:
            return self._seen[oid]
        try:
            data = gzip.decompress(self._path(oid).read_bytes())
        except FileNotFoundError:
            raise KeyError(f"no object {oid}") from None
        if hashlib.sha256(data).hexdigest() != oid:
            raise ValueError(f"object {oid} does not match its name: the store is damaged there")
        obj = json.loads(data)
        if len(self._seen) > 4000:
            self._seen.clear()
        self._seen[oid] = obj
        return obj

    # ---- contents, versions, states
    def content(self, rows: list[list]) -> str:
        return self.put({"t": "content", "rows": sorted(rows, key=_canon)})

    def version(self, content: str, base: str | None, who: str, how: dict | None = None, local: bool = False, at: str | None = None) -> str:
        return self.put({"t": "version", "content": content, "base": base, "who": who, "at": at or _now(), "how": how or {}, "local": bool(local)})

    def state(self, facts: dict[str, str], parent: str | None, who: str, note: str = "", at: str | None = None, meta: dict | None = None) -> str:
        """A state. `meta` — what rides on a step beside its facts (the act's words, an adoption's mark): kept in the state only
        where it is given, so every state made without it keeps the name it always had."""
        obj = {"t": "state", "facts": dict(facts), "parent": parent, "who": who, "at": at or _now(), "note": note}
        if meta:
            obj["meta"] = dict(meta)
        return self.put(obj)

    def meta(self, sid: str) -> dict:
        return self.get(sid).get("meta") or {}

    def facts(self, sid: str) -> dict[str, str]:
        return self.get(sid)["facts"]

    def rows(self, sid: str, key: str) -> list[list]:
        return self.get(self.get(self.facts(sid)[key])["content"])["rows"]

    def calculated(self, vid: str) -> bool:
        """Whether a version is calculated content: placed in a state with how it was made, never exchanged between states."""
        return bool(self.get(vid).get("lineage"))

    def inputs(self, sid: str) -> dict[str, str]:
        """The facts of a state that are not calculated: what anything calculated in it can be worked from."""
        return {k: v for k, v in self.facts(sid).items() if not self.calculated(v)}

    def base_of(self, vid: str) -> str:
        """The committed version a version stands on: itself, or — a person's own change — the one it was made from."""
        v = self.get(vid)
        return v["base"] if v["local"] and v["base"] else vid

    # ---- refs: the state that counts under a name; compare-and-swap, every move logged
    def _ref(self, name: str) -> pathlib.Path:
        if not re.fullmatch(r"[A-Za-z0-9@._-]+(/[A-Za-z0-9@._-]+)*", name) or ".." in name:
            raise ValueError(f"not a ref name: {name!r}")
        return self.root / "refs" / (name + ".ref")

    def ref(self, name: str) -> str | None:
        try:
            return self._ref(name).read_text(encoding="utf-8").strip() or None
        except FileNotFoundError:
            return None

    def move(self, name: str, to: str, expect: str | None, who: str, note: str = "") -> None:
        """Point `name` at state `to`, if it still points at `expect` (None: does not exist yet). Otherwise Conflict."""
        self.get(to)
        path = self._ref(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        lock = path.with_suffix(".lock")
        deadline = time.monotonic() + 5
        while True:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                break
            except FileExistsError:
                if time.monotonic() > deadline:
                    try:                          # a lock left by a writer that died: older than any honest hold
                        if time.time() - lock.stat().st_mtime > 30:
                            lock.unlink()
                            continue
                    except FileNotFoundError:
                        continue
                    raise Conflict(f"{name} is being moved by someone else") from None
                time.sleep(0.01)
        try:
            if self.ref(name) != expect:
                raise Conflict(f"{name} has moved on since it was read")
            tmp = path.with_suffix(".tmp")
            tmp.write_text(to, encoding="utf-8")
            os.replace(tmp, path)
            with path.with_suffix(".log").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at": _now(), "who": who, "from": expect, "to": to, "note": note}) + "\n")
        finally:
            try:
                lock.unlink()
            except FileNotFoundError:
                pass

    def history(self, name: str) -> list[dict]:
        try:
            return [json.loads(x) for x in self._ref(name).with_suffix(".log").read_text(encoding="utf-8").splitlines() if x.strip()]
        except FileNotFoundError:
            return []

    # ---- the course a state was reached by, and the difference between two states
    def course(self, sid: str, stop=None) -> list[str]:
        """A state and every state it was made from, latest first, as far as the first one `stop` holds (included)."""
        out = []
        while sid:
            out.append(sid)
            if stop and sid in stop:
                break
            sid = self.get(sid).get("parent")
        return out

    def differ(self, a: str, b: str) -> list[str]:
        """The keys whose content differs between two states — held by one alone, or held by both with different rows. A
        fact changed and changed back is no difference: it is content that is compared, not the version it came in."""
        fa, fb = self.facts(a), self.facts(b)
        cid = lambda v: self.get(v)["content"] if v else None
        return sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k) and cid(fa.get(k)) != cid(fb.get(k)))

    # ---- what is done with states. Each returns a new state; none changes one.
    def commit(self, name: str, contents: dict[str, list[list]], who: str, note: str = "", how: dict | None = None,
               meta: dict | None = None, at: str | None = None) -> tuple[str, list[str]]:
        """Make `contents` the committed state under `name`: every fact given, whole. A fact whose content has not changed
        keeps its version; one that has gets a new version made from the old; one no longer given is gone from the new
        state (its versions stay in the store). Returns (state, the keys that changed)."""
        old = self.ref(name)
        was = self.facts(old) if old else {}
        now, changed = {}, []
        for key, rows in contents.items():
            cid = self.content(rows)
            prev = was.get(key)
            if prev and self.get(prev)["content"] == cid:
                now[key] = prev
            else:
                now[key] = self.version(cid, prev, who, how or {"source": "committed"})
                changed.append(key)
        changed += [k for k in was if k not in now]
        if old and not changed:
            return old, []
        sid = self.state(now, old, who, note, at=at, meta=meta)
        self.move(name, sid, old, who, note)
        return sid, changed

    def change(self, sid: str, key: str, rows: list[list], who: str, how: dict | None = None) -> str:
        """A person's own change to one fact: a new version of that fact alone, made from the committed version theirs
        stands on. Content equal to that version's is no change: the fact goes back to it."""
        facts = dict(self.facts(sid))
        if key in facts and self.calculated(facts[key]):
            raise ValueError(f"{key} is calculated in this state: it is worked again, not changed")
        base = self.base_of(facts[key]) if key in facts else None
        cid = self.content(rows)
        if base and self.get(base)["content"] == cid:
            if facts[key] == base:
                return sid
            facts[key] = base
        else:
            facts[key] = self.version(cid, base, who, how, local=True)
        return self.state(facts, sid, who, "change")

    def revert(self, sid: str, keys: list[str], who: str) -> str:
        """Each fact back to the committed version the person's own stands on."""
        facts = dict(self.facts(sid))
        moved = False
        for k in keys:
            if k in facts and facts[k] != self.base_of(facts[k]):
                facts[k] = self.base_of(facts[k]); moved = True
        return self.state(facts, sid, who, "revert") if moved else sid

    def pull(self, sid: str, committed: str, keys: list[str], who: str) -> str:
        """Each fact as the committed state now holds it — taken, added, or dropped where the committed state has none."""
        facts, theirs = dict(self.facts(sid)), self.facts(committed)
        moved = False
        for k in keys:
            if any(v and self.calculated(v) for v in (facts.get(k), theirs.get(k))):
                continue                          # calculated content is never taken from another state
            if facts.get(k) != theirs.get(k):
                moved = True
                if k in theirs:
                    facts[k] = theirs[k]
                else:
                    facts.pop(k, None)
        return self.state(facts, sid, who, "pull") if moved else sid

    def changed(self, sid: str) -> list[str]:
        """The facts a state holds as a person's own change."""
        return [k for k, v in self.facts(sid).items() if self.get(v)["local"]]

    def behind(self, sid: str, committed: str) -> list[str]:
        """The facts where the committed state has moved on from what this state stands on (or holds one this has not)."""
        mine, theirs = self.inputs(sid), self.inputs(committed)
        return [k for k in set(mine) | set(theirs) if (self.base_of(mine[k]) if k in mine else None) != theirs.get(k)]

    # ---- calculated content: kept in a state with its lineage — the inputs, the rule and the scope it was worked from
    def rule(self, name: str, text: dict[str, str]) -> str:
        """A version of a calculation, named by its own text and kept like any other content."""
        return self.put({"t": "rule", "name": name, "text": dict(text)})

    def derive(self, sid: str, results: dict[str, list[list]], who: str, rule: str, scope=None, note: str = "") -> str:
        """Place calculated content in a state: each of `results` as worked from this state's inputs by `rule` over `scope`.
        The lineage names every input version, so the figure can be worked again and a later difference put down to what moved."""
        ins = self.put({"t": "inputs", "facts": self.inputs(sid)})
        lineage = {"rule": rule, "inputs": ins, "scope": scope}
        facts = dict(self.facts(sid))
        for key, rows in results.items():
            if key in facts and not self.calculated(facts[key]):
                raise ValueError(f"{key} is a fact in this state: a calculation cannot replace it")
            facts[key] = self.put({"t": "version", "content": self.content(rows), "base": None, "who": who, "at": _now(), "how": {}, "local": False, "lineage": lineage})
        return self.state(facts, sid, who, note or "derive")

    def lineage(self, sid: str, key: str) -> dict | None:
        v = self.facts(sid).get(key)
        return self.get(v).get("lineage") if v else None

    def since(self, sid: str, key: str) -> list[str]:
        """The inputs that have changed in this state since `key` was worked: empty when it is in step with the state it is in."""
        lin = self.lineage(sid, key)
        if not lin:
            raise KeyError(f"{key} is not calculated in this state")
        was, now = self.get(lin["inputs"])["facts"], self.inputs(sid)
        return sorted(k for k in set(was) | set(now) if was.get(k) != now.get(k))

    def push(self, name: str, sid: str, keys: list[str], who: str, note: str = "") -> tuple[str, str]:
        """Offer a person's own versions of `keys` as the committed ones under `name`. Refused — Conflict, naming the facts —
        where the committed state no longer holds what a version was made from. Returns (the new committed state, the
        person's state now standing on it). Whether `who` may push these facts is the caller's to decide before calling."""
        committed = self.ref(name)
        if not committed:
            raise Conflict(f"nothing is committed under {name}")
        theirs, mine = dict(self.facts(committed)), dict(self.facts(sid))
        stale = [k for k in keys if k in mine and self.get(mine[k])["local"] and self.get(mine[k])["base"] != theirs.get(k)]
        if stale:
            raise Conflict("the committed plan has moved on from what these were made from", stale)
        pushed = False
        for k in keys:
            v = self.get(mine[k]) if k in mine else None
            if not v or not v["local"]:
                continue
            theirs[k] = mine[k] = self.version(v["content"], theirs.get(k), who, dict(v["how"], pushed_from=mine[k]))
            pushed = True
        if not pushed:
            return committed, sid
        new = self.state(theirs, committed, who, note or "push")
        self.move(name, new, committed, who, note or "push")
        return new, self.state(mine, sid, who, "pushed")
