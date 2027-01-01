# tet-gibo

기보: a game of Hangame Tetris written down and signed, so that nobody has to be believed. A record is
text. Files of records can be copied, joined with `cat`, searched with `grep`, kept in git.

**Here:** the form of a record, who signed it, and whether it is true. **Not here:** what it brings the players
([naegong]), and where records are kept and how they get around ([bang]).

    gibo key me                          a key for a player or a judge
    gibo check FILE...                   is every record true?
    gibo merge [-t TRUST] FILE...        many files as one, each game once
    gibo gold KEY DATE PREV FILE...      the day's gold block
    gibo assay GOLD PREV FILE...         is it true, and is everything in it still there?

Python 3.10 or later and [tet-mino][mino], which plays the moves again, and nothing else:

    pip install git+https://github.com/pie27182/tet-gibo

Without installing it is `python3 -m gibo`, with the folder of tet-mino in `PYTHONPATH`. As a library:

```python
import gibo

for text in gibo.split(open("2027-01-01").read()):
    record = gibo.read(text)                         # ValueError, if it is not true
    print(record.mode, [(seat.place, seat.name) for seat in record.seats])
```

## A record

    gibo 1
    game noitems 1798776635 1            the mode, when it began, and the seat of whose room it was
    judge <key>                          whose word decides how it ended
    seat 1 0 <key> <prev> mino           seat, team, player, its game before this one, its name
    seat 2 0 <key> - yayaya              "-": its first
    sign 1 <signature>                   a player signs all lines above the first "sign"
    sign 2 <signature>
    end 50000                            ms
    out 1 2 50000 0 0 0 0 0 0 0 stay T0e1...
    out 2 1 50000 0 0 0 0 0 0 0 stay -
    seal <signature>                     the judge signs all above, up to this space

After `out` come seat, place, ms, lines, lines sent, both of these in a thousand minutes, combo, points,
Happy Cubes won, `stay` or `left`, and the moves, "-" when they are not written down. They are what the
player's client counted.

Whose room it was is 0 if that one sat the game out. Points are what Single Mode gave. In a race they are
the star blocks that one has cleared, and lines sent are how many there were; in Painting they are percent.

An empty line ends it. What the players sign is known as the game begins, and their programs sign it while
they play. Nobody waits for that: a game counts without a signature, too, and nobody can undo one by not
signing. Then there is only the judge's word that the player was in it. The id of a game is the hash of
what there is to sign. `prev` is
such an id, so every player has a chain of games, and every game ties two to six chains together.

Signatures are Ed25519, hashes the first 32 bytes of SHA-512. There is one way only to write a record, so
that nobody can change one and leave its meaning. Games without items are played again when read: moves
against the rules, or other figures than the moves give, make the record false. Records of the other modes
carry no moves yet.

Two records of one game that end differently, both sealed, show that the judge lied. Both are kept as
proof and the game counts for nobody.

## A deed

What a player does between games, such as buying something, is a record of the same kind, with one player,
in the same chain. In place of the second line it has

    deed 1798783924 buy PF0HT10004D003 1

The words, up to 2,000 bytes, are for [naegong], which knows what they are worth. The judge seals it without an end.

## A gold block

After the original's prize, a block of pure gold. At six in the morning in Seoul, when the original's
day began, a judge lists the day's games, puts in the hash of the day before and signs. From then on
nobody can take a game out of that day, change its end or slip one in unnoticed. The block is one
small file; [`ots stamp`](https://opentimestamps.org) on it ties the day to Bitcoin for nothing.

## The program

| | |
|---|---|
| `gibo/__init__.py` | keys, a record, many records |
| `gibo/gold.py` | gold blocks |
| `gibo/ed25519.py` | signatures in Python alone: two milliseconds to check one |
| `gibo/__main__.py` | the commands above |
| `test.py` | `python3 -m unittest` |

**To change the form** think of the records that are there: they have to be read for ever. Something new gets a mode or a
word of its own, as deeds did.

A part of [tet-pcbang](https://github.com/pie27182/tet-pcbang), which has the map and [the rules for changes][rules].

[mino]: https://github.com/pie27182/tet-mino
[naegong]: https://github.com/pie27182/tet-naegong
[bang]: https://github.com/pie27182/tet-bang
[rules]: https://github.com/pie27182/tet-pcbang/blob/main/CONTRIBUTING.md
