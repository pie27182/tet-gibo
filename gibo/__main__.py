"""gibo key FILE                     make a key, show its public half
gibo check FILE...                is every record true? says which are not
gibo merge [-t TRUST] FILE...     all of them as one, each game once
gibo gold KEY DATE PREV FILE...   the day's gold block; PREV is the one before, or -
gibo assay GOLD PREV FILE...      is the block true, and is everything in it still there?"""

import sys
from pathlib import Path

import gibo
from gibo import gold


def text(path):
    return Path(path).read_bytes().decode()


def read(paths):
    """Each record, or what is wrong with it."""
    for path in paths:
        for number, one in enumerate(gibo.split(text(path)), 1):
            try:
                yield gibo.read(one), ""
            except ValueError as wrong:
                yield None, f"{path}: record {number}: {wrong}"


def true(paths):
    """Those with which nothing is wrong; about the others a word."""
    for record, wrong in read(paths):
        if wrong:
            print(wrong, file=sys.stderr)
        else:
            yield record


def run(words):
    match words:
        case ["key", path]:
            print(gibo.make_key(path))
        case ["check", _, *_]:
            wrong = [wrong for _, wrong in read(words[1:]) if wrong]
            print(*wrong, sep="\n", end="\n" * bool(wrong))
            return bool(wrong)
        case ["merge", "-t", trust, _, *_]:
            trust = gibo.judges(text(trust))
            merged = gibo.merge(record for record in true(words[3:]) if record.judge in trust)
            sys.stdout.write(gibo.join(merged))
        case ["merge", _, *_]:
            sys.stdout.write(gibo.join(gibo.merge(true(words[1:]))))
        case ["gold", key, date, before, _, *_]:
            before = text(before) if before != "-" else ""
            sys.stdout.write(gold.cast(gibo.read_key(key), date, before, true(words[4:])))
        case ["assay", block, before, _, *_]:
            before = text(before) if before != "-" else ""
            games, lost = gold.assay(text(block), before, true(words[3:]))
            print(*lost, sep="", end="")
            print(f"{games} games, {len(lost)} of them gone or changed")
            return bool(lost)
        case _:
            return __doc__


def main():
    try:
        sys.exit(run(sys.argv[1:]))
    except (OSError, ValueError) as wrong:
        sys.exit(f"gibo: {wrong}")


if __name__ == "__main__":
    main()
