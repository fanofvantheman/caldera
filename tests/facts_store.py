"""Checks of the fact store (`facts.store`): run `uv run python -m tests.facts_store` from build/. Prints one line a check."""
from __future__ import annotations

import gzip
import pathlib
import tempfile

from facts.store import Conflict, Store, key_of, parts_of

D, S = key_of("demand", "Canned fruit", "MEL"), key_of("service", "C")


def run() -> int:
    bad = 0

    def check(name, ok):
        nonlocal bad
        bad += 0 if ok else 1
        print(("ok   " if ok else "FAIL ") + name)

    with tempfile.TemporaryDirectory() as tmp:
        st = Store(tmp)
        c1, ch = st.commit("committed/p", {D: [["a", "w1", 10.0], ["b", "w1", 5.0]], S: [["a", 0.95]]}, "run")
        check("a first commit names every fact as changed", sorted(ch) == sorted([D, S]))
        check("a key reads back as its parts", parts_of(D) == ["demand", "Canned fruit", "MEL"])
        check("rows read back, in a settled order whatever order they were given", st.rows(c1, D) == [["a", "w1", 10.0], ["b", "w1", 5.0]]
              and Store(tmp).content([["b", "w1", 5.0], ["a", "w1", 10.0]]) == st.get(st.facts(c1)[D])["content"])
        c1b, ch = st.commit("committed/p", {D: [["b", "w1", 5.0], ["a", "w1", 10.0]], S: [["a", 0.95]]}, "run")
        check("committing the same content again changes nothing and makes no new state", c1b == c1 and ch == [])
        n_before = sum(1 for _ in pathlib.Path(tmp, "objects").rglob("*.gz"))

        mine = c1                                 # a person's state starts as the committed one: no copy
        m1 = st.change(mine, D, [["a", "w1", 11.0], ["b", "w1", 5.5]], "ann", {"move": "pct", "pct": 10})
        check("a change writes one content, one version and one state — nothing else", sum(1 for _ in pathlib.Path(tmp, "objects").rglob("*.gz")) == n_before + 3)
        check("the changed fact is the person's own; the other is still the committed version", st.changed(m1) == [D] and st.facts(m1)[S] == st.facts(c1)[S])
        check("the committed state is untouched by it", st.rows(c1, D) == [["a", "w1", 10.0], ["b", "w1", 5.0]] and st.ref("committed/p") == c1)
        v = st.get(st.facts(m1)[D])
        check("the version says what it was made from, by whom and how", v["base"] == st.facts(c1)[D] and v["who"] == "ann" and v["how"]["pct"] == 10 and v["local"])
        m2 = st.change(m1, D, [["a", "w1", 12.0], ["b", "w1", 6.0]], "ann", {"move": "pct", "pct": 20})
        check("a second change to the same fact still stands on the committed version, not on the first change", st.get(st.facts(m2)[D])["base"] == st.facts(c1)[D])
        m3 = st.change(m2, D, [["a", "w1", 10.0], ["b", "w1", 5.0]], "ann")
        check("changing a fact back to what it stands on is no change at all", st.changed(m3) == [] and st.facts(m3)[D] == st.facts(c1)[D])
        check("reset puts a fact back on what it was made from", st.facts(st.revert(m2, [D], "ann")) == st.facts(c1))
        check("two people making the same change share its content", st.get(st.facts(st.change(c1, D, [["a", "w1", 12.0], ["b", "w1", 6.0]], "bob"))[D])["content"] == st.get(st.facts(m2)[D])["content"])

        c2, ch = st.commit("committed/p", {D: [["a", "w1", 30.0], ["b", "w1", 5.0]], S: [["a", 0.95]]}, "run")
        check("a new commit versions only the fact that changed", ch == [D] and st.facts(c2)[S] == st.facts(c1)[S] and st.get(st.facts(c2)[D])["base"] == st.facts(c1)[D])
        check("the person's state still reads as it did: a commit does not reach it", st.rows(m2, D) == [["a", "w1", 12.0], ["b", "w1", 6.0]])
        check("and it knows the committed plan has moved on for that fact only", st.behind(m2, c2) == [D] and st.behind(m2, c1) == [])
        try:
            st.push("committed/p", m2, [D], "ann"); refused = False
        except Conflict as e:
            refused = e.keys == [D]
        check("a push made from a version the committed plan has left is refused, naming the fact", refused and st.ref("committed/p") == c2)
        m4 = st.pull(m2, c2, [D], "ann")
        check("pull takes the committed version and drops the person's own", st.facts(m4)[D] == st.facts(c2)[D] and st.changed(m4) == [])
        m5 = st.change(m4, S, [["a", 0.97]], "ann", {"move": "level", "level": 0.97})
        c3, m6 = st.push("committed/p", m5, [S], "ann")
        check("a push from the current committed version lands", st.ref("committed/p") == c3 and st.rows(c3, S) == [["a", 0.97]] and st.facts(c3)[D] == st.facts(c2)[D])
        check("after it the person holds the committed version, nothing of their own", st.changed(m6) == [] and st.facts(m6)[S] == st.facts(c3)[S] and st.behind(m6, c3) == [])
        check("the committed version records who pushed and from what", st.get(st.facts(c3)[S])["who"] == "ann" and st.get(st.facts(c3)[S])["how"]["pushed_from"] == st.facts(m5)[S])
        check("every move of the committed name is kept, in order", [h["to"] for h in st.history("committed/p")] == [c1, c2, c3])
        check("an earlier committed state still reads whole", st.rows(c1, D) == [["a", "w1", 10.0], ["b", "w1", 5.0]] and st.rows(c1, S) == [["a", 0.95]])
        try:
            st.move("committed/p", c1, c1, "x"); stale = False
        except Conflict:
            stale = True
        check("a name moves only from the state it was read at", stale and st.ref("committed/p") == c3)
        st.move("mine/p/ann", m6, None, "ann")
        check("a person's state has a name of its own", st.ref("mine/p/ann") == m6)
        try:
            st.ref("../outside"); escaped = True
        except ValueError:
            escaped = False
        check("a name cannot reach outside the store", not escaped)

        # calculated content: kept with its lineage, in step or not with the state it is in, never exchanged
        R = key_of("calculated", "replen")
        rule = st.rule("distribution", {"calc.py": "v1"})
        base = st.ref("committed/p")
        k1 = st.derive(base, {R: [[{"fig": 1}]]}, "ann", rule, scope=["P1"])
        check("a calculated figure is kept with the inputs, rule and scope it was worked from",
              st.lineage(k1, R)["rule"] == rule and st.lineage(k1, R)["scope"] == ["P1"] and st.get(st.lineage(k1, R)["inputs"])["facts"] == st.inputs(base))
        check("freshly worked, it is in step with its state", st.since(k1, R) == [])
        k2 = st.change(k1, S, [["a", 0.5]], "ann", {"move": "level"})
        check("a change to an input leaves the figure as it was and names the input that moved", st.rows(k2, R) == [[{"fig": 1}]] and st.since(k2, R) == [S])
        k3 = st.derive(k2, {R: [[{"fig": 2}]]}, "ann", rule, scope=["P1"])
        check("worked again, it is in step again", st.since(k3, R) == [] and st.rows(k3, R) == [[{"fig": 2}]])
        check("a calculated figure is not a person's change and not behind the committed plan", R not in st.changed(k3) and R not in st.behind(k3, base))
        k4 = st.pull(k3, base, [R, S], "ann")
        check("a pull never takes or drops a calculated figure", R in st.facts(k4) and st.rows(k4, R) == [[{"fig": 2}]] and st.since(k4, R) == [S])
        try:
            st.change(k3, R, [[{"fig": 9}]], "ann"); typed = True
        except ValueError:
            typed = False
        check("a calculated figure cannot be changed as if it were a fact", not typed)
        try:
            st.derive(k3, {S: [[1]]}, "ann", rule); over = True
        except ValueError:
            over = False
        check("a calculation cannot replace a fact", not over)
        check("a rule is named by its text: the same text is the same rule, other text another", st.rule("distribution", {"calc.py": "v1"}) == rule and st.rule("distribution", {"calc.py": "v2"}) != rule)

        x1 = st.change(k3, S, st.rows(k3, S) + [["zz", 1]], "ann")
        x2 = st.change(x1, S, st.rows(k3, S), "ann")
        check("a state's course runs back through every state it was made from, as far as asked", st.course(x2)[:2] == [x2, x1] and k3 in st.course(x2) and st.course(x2, {x1}) == [x2, x1])
        check("two states differ where content differs: a fact changed and changed back is no difference", st.differ(k3, x1) == [S] and st.differ(k3, x2) == [])

        oid = st.facts(c1)[D]
        path = st._path(oid)
        path.write_bytes(gzip.compress(b'{"t":"version","content":"tampered"}'))
        try:
            Store(tmp).get(oid); caught = False
        except ValueError:
            caught = True
        check("an object altered on disk is caught when read", caught)
    print(f"{'FAILED' if bad else 'passed'}: {bad} failing")
    return bad


if __name__ == "__main__":
    raise SystemExit(run())
