"""Versioned facts, copy on write: how a plan's inputs are held so that many states of one plan can stand side by side
without copies, and nothing once written is ever changed.

    content   the whole content of one fact, as rows; named by its own hash, so equal content is one object
    version   one content as a version of a fact: what it was made from, by whom, when, how, and whether it is a
              person's own change (`local`) or a committed one
    state     which version of every fact a state of the plan holds, and the state it came from
    ref       a name for the state that currently counts — "committed/…", "mine/…" — moved only by compare-and-swap,
              every move logged

A fact's key is a list — its kind, then its scope: ["demand", "Canned fruit", "MEL"]. What a kind means and how its rows
read belongs to the build that uses the store (`facts.inputs`); the store knows nothing of planning.

Objects are canonical JSON, gzipped, under objects/, written once and never rewritten; reading one checks it against its
name. Nothing here is specific to a face, a warehouse or a calculation: `Store(root)` and plain data."""
from .store import Conflict, Store

__all__ = ["Conflict", "Store"]
