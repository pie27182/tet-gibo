"""gibo (기보): a game of Hangame Tetris written down and signed, so that nobody has to be believed.
README.md has the form of a record.

    parse(text)         the Record in a text, if it is written as one
    read(text)          and only if it is true: its signatures, and its moves by the rules
    split(text)         the records of a file, as texts
    merge(records)      each game once, in an order that does not depend on how they came"""

import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import date, timedelta
from hashlib import sha512
from pathlib import Path

import mino

from . import ed25519

SINGLE = ("marathon", "forty", "ultra")
MODES = ("items", "noitems", "race", "survival", "painting", *SINGLE)
LONGEST, DEED, NAME = 1 << 16, 2000, 24     # bytes of a record, of a deed's words, of a name
KEY = re.compile("[0-9a-f]{64}")
SIGNATURE = re.compile("[0-9a-f]{128}")
WORDS = re.compile("[^\0-\x1f\x7f]+")
WORD = re.compile("[^\0-\x20\x7f]+")


# ---- keys, signatures and hashes are in hex

def make_key(path):
    """A key of a player or a judge, in a file for nobody else to read. Its public half."""
    seed = secrets.token_hex(32)
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write(seed + "\n")
    return public(seed)


def read_key(path):
    seed = Path(path).read_text().strip()
    if not KEY.fullmatch(seed):
        raise ValueError(f"{path}: there is no key in it")
    return seed


def hash(text):
    return sha512(text.encode()).hexdigest()[:64]


def public(seed):
    return ed25519.public(bytes.fromhex(seed)).hex()


def sign(seed, text):
    return ed25519.sign(bytes.fromhex(seed), text.encode()).hex()


def signed(key, text, signature):
    return ed25519.signed(bytes.fromhex(key), text.encode(), bytes.fromhex(signature))


# ---- a record

@dataclass(slots=True)
class Seat:
    seat: int
    team: int
    key: str
    prev: str                               # the player's record before this one; "-": the first
    name: str
    sign: str = ""                          # "": the player has not signed
    # how it ended, as its client counted
    place: int = 0
    ms: int = 0
    lines: int = 0
    sent: int = 0
    speed: int = 0                          # lines, and lines sent, in 1000 minutes
    attack: int = 0
    combo: int = 0
    score: int = 0                          # points, star blocks or percent
    cube: int = 0                           # 1: it won a Happy Cube
    how: str = "stay"                       # or "left"
    moves: str = "-"                        # not written down


@dataclass(slots=True)
class Record:
    """A game; or a deed, which its one player does between games."""
    mode: str                               # one of MODES, or "deed"
    time: int                               # when it began, seconds since 1970
    judge: str
    seats: list = field(default_factory=list)
    host: int = 0                           # the seat of whose room it was
    deed: str = ""                          # its words
    ms: int = 0
    seal: str = ""
    text: str = ""                          # all of it, once it has been written
    id: str = ""                            # the hash of what the players sign

    def opening(self):
        """What the players sign."""
        what = (f"deed {self.time} {self.deed}" if self.mode == "deed" else
                f"game {self.mode} {self.time} {self.host}")
        return f"gibo 1\n{what}\njudge {self.judge}\n" + "".join(
            [f"seat {s.seat} {s.team} {s.key} {s.prev} {s.name}\n" for s in self.seats])

    def ending(self):
        """What the judge adds; a deed has nothing but the seal."""
        return "" if self.mode == "deed" or not self.seal else f"end {self.ms}\n" + "".join(
            [f"out {s.seat} {s.place} {s.ms} {s.lines} {s.sent} {s.speed} {s.attack} "
             f"{s.combo} {s.score} {s.cube} {s.how} {s.moves}\n" for s in self.seats])

    def write(self, seed=""):
        """Puts all that there is of it into its text, and the seal of a judge with this seed."""
        self.seal = self.seal or seed and "0"
        signs = "".join([f"sign {s.seat} {s.sign}\n" for s in self.seats if s.sign])
        opening = self.opening()
        self.id = hash(opening)
        self.text = opening + signs + self.ending() + ("seal " if self.seal else "")
        if seed:
            self.seal = sign(seed, self.text)
        self.text += f"{self.seal}\n" if self.seal else ""
        return self.text


def parse(text):
    """ValueError: it is not written as a record. This does not check if it is true."""
    record, seats = None, iter(())
    try:
        for line in text.removesuffix("\n").split("\n")[1:]:
            word, *rest = line.split(" ")
            if word == "deed":
                record = Record("deed", int(rest[0]), "", deed=" ".join(rest[1:]))
            elif word == "game":
                record = Record(rest[0], int(rest[1]), "", host=int(rest[2]))
            elif word == "judge":
                record.judge = rest[0]
            elif word == "seat":
                record.seats.append(Seat(int(rest[0]), int(rest[1]), *rest[2:5]))
            elif word == "sign":
                next(seat for seat in record.seats if str(seat.seat) == rest[0]).sign = rest[1]
            elif word == "end":
                record.ms, seats = int(rest[0]), iter(record.seats)
            elif word == "out":
                seat = next(seats)
                (seat.place, seat.ms, seat.lines, seat.sent, seat.speed, seat.attack, seat.combo,
                 seat.score, seat.cube) = map(int, rest[1:10])
                seat.how, seat.moves = rest[10:]
            elif word == "seal":
                record.seal = rest[0]
        proper = record.write() == text and _proper(record)     # there is one way to write it
    except (AttributeError, IndexError, StopIteration, TypeError, ValueError):
        proper = False
    if not proper:
        raise ValueError("this is not written as a record")
    return record


def _proper(record):
    """Its numbers are in their bounds, and its words are what they have to be."""
    seats, alone = record.seats, record.mode not in MODES[:5]
    numbers = [seat.seat for seat in seats]
    return (
        record.mode in (*MODES, "deed") and 0 <= record.time < 10**11
        and len(record.text.encode()) <= LONGEST and KEY.fullmatch(record.judge)
        and (not record.deed if record.mode != "deed" else
             WORDS.fullmatch(record.deed) and len(record.deed.encode()) <= DEED)
        and (len(seats) == 1 if alone else 2 <= len(seats) <= 6)
        and numbers == sorted(set(numbers) & {1, 2, 3, 4, 5, 6})
        and record.host in (0, *numbers) and 0 <= record.ms <= 86400000
        and len({seat.key for seat in seats}) == len(seats)
        and (not record.seal or SIGNATURE.fullmatch(record.seal))
        and all(_proper_seat(seat, record) for seat in seats))


def _proper_seat(seat, record):
    playable = record.mode == "noitems" or record.mode in SINGLE
    return (
        KEY.fullmatch(seat.key) and (seat.prev == "-" or KEY.fullmatch(seat.prev))
        and 0 <= seat.team <= 3 and WORD.fullmatch(seat.name) and len(seat.name.encode()) <= NAME
        and (not seat.sign or SIGNATURE.fullmatch(seat.sign))
        and (not record.seal or record.mode == "deed" or 1 <= seat.place <= len(record.seats))
        and 0 <= seat.ms <= record.ms and 0 <= seat.score < 10**9
        and all(0 <= n < 10**7 for n in (seat.lines, seat.sent, seat.combo))
        and 0 <= seat.speed < 10**10 and 0 <= seat.attack < 10**10
        and seat.cube in (0, 1) and seat.how in ("stay", "left")
        and (seat.moves == "-" or playable and WORD.fullmatch(seat.moves)))


def check(record):
    """ValueError: a signature is false, or the moves cannot be. Who has not signed has only the
    judge's word for it; without that all have to."""
    opening = record.opening()
    for seat in record.seats:
        if not (signed(seat.key, opening, seat.sign) if seat.sign else record.seal):
            raise ValueError(f"{seat.name} has not signed this")
    if record.seal:
        if not signed(record.judge, record.text[:-129], record.seal):
            raise ValueError("the judge has not sealed this")
        for seat in record.seats:
            if seat.moves != "-":
                tally = mino.read(seat.moves)
                if (tally.lines, tally.best) != (seat.lines, seat.combo):
                    raise ValueError(f"the moves of {seat.name} give {tally.lines} lines and a "
                                     f"combo of {tally.best}")
    return record


def read(text):
    return check(parse(text))


# ---- many

def split(text):
    """An empty line ends a record."""
    return [record + "\n" for record in re.split("\n\n+", text.strip("\n")) if record]


def join(records):
    return "".join([record.text + "\n" for record in records])


def merge(records):
    """Of a game stays the record that is sealed, not the open one. Of two sealed ones that end in
    the same way stays one; of those that do not, two: that is enough to show that the judge lied,
    and the game counts for nobody."""
    kept = []
    for record in sorted(records, key=lambda it: (it.id, not it.seal, it.ending(), it.text)):
        same = [other for other in kept[-2:] if other.id == record.id]
        if not same or len(same) < 2 and record.seal and record.ending() != same[0].ending():
            kept.append(record)
    return kept


def disputed(merged):
    """The games that are there twice."""
    return {one.id for one, other in zip(merged, merged[1:]) if one.id == other.id}


def judges(text):
    """Whom one trusts: a judge's key at the beginning of a line, and after it what one likes."""
    return set(re.findall("^[0-9a-f]{64}", text, re.M))


def day(time):
    """2027-01-01. It begins at six in the morning in Seoul, as in the original."""
    return (date(1970, 1, 1) + timedelta((time + 3 * 3600) // 86400)).isoformat()
