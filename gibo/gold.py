"""A gold block, after the original's prize: the games of a day, by one line for each, and the hash
of the block before, sealed by a judge. Who keeps it can show that a game is gone or changed."""

import re

from . import day, hash, merge, public, sign, signed

FORM = re.compile("gold 1\nday [0-9-]{10}\nprev ([0-9a-f]{64}|-)\nby ([0-9a-f]{64})\n"
                  "((?:game [0-9a-f]{64} [0-9a-f]{64}\n)*)seal ([0-9a-f]{128})\n")


def _lines(records):
    return [f"game {record.id} {hash(record.ending())}\n" for record in merge(records)]


def cast(seed, date, before, records):
    """before: the block of the day before, or "" for the first one."""
    games = "".join(_lines(record for record in records if day(record.time) == date))
    block = (f"gold 1\nday {date}\nprev {before and hash(before) or '-'}\nby {public(seed)}\n"
             f"{games}seal ")
    return f"{block}{sign(seed, block)}\n"


def assay(block, before, records):
    """How many games it has, and those lines of it that are true no more."""
    form = FORM.fullmatch(block)
    if not form or not signed(form[2], block[:-129], form[4]):
        raise ValueError("the seal is not right")
    if form[1] != (before and hash(before) or "-"):
        raise ValueError("it does not follow that block")
    games = form[3].splitlines(keepends=True)
    there = set(_lines(records))
    return len(games), [game for game in games if game not in there]
