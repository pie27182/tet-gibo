import random
import tempfile
import unittest
from pathlib import Path

import gibo
from gibo import __main__ as program
from gibo import ed25519, gold

SEEDS = [(bytes([number]) * 32).hex() for number in range(5)]
KEYS = [gibo.public(seed) for seed in SEEDS]
JUDGE = 4


def game(time=1798776635, mode="noitems", players=2, moves="I0a1T0e1", **end):
    """One that is signed and sealed; the last player has won."""
    record = gibo.Record(mode, time, KEYS[JUDGE], [
        gibo.Seat(number + 1, 0, KEYS[number], "-", f"player{number}", place=players - number)
        for number in range(players)], host=2, ms=50000)
    sign(record)
    record.seats[0].moves = moves
    for name, value in end.items():
        setattr(record.seats[0], name, value)
    record.write(SEEDS[JUDGE])
    return record


def sign(record):
    for seat in record.seats:
        seat.sign = gibo.sign(SEEDS[KEYS.index(seat.key)], record.opening())
    record.write()


class Records(unittest.TestCase):
    def test_reading_gives_what_was_written(self):
        record = game()
        self.assertEqual(gibo.read(record.text), record)
        self.assertEqual(record.id, gibo.hash(record.text[:record.text.index("sign 1")]))
        self.assertEqual(record.seats[1].place, 1)

    def test_nothing_can_be_changed(self):
        text, dice = game().text, random.Random(1)
        for at in dice.sample(range(len(text)), 150):
            changed = text[:at] + ("1" if text[at] != "1" else "2") + text[at + 1:]
            with self.assertRaises(ValueError, msg=changed):
                gibo.read(changed)
        for at in range(0, len(text), 5):
            with self.assertRaises(ValueError, msg=text[:at]):
                gibo.read(text[:at])

    def test_there_is_one_way_to_write_it(self):
        text = game().text
        for old, new in ((" 1798776635", " +1798776635"), (" 50000", " 050000"), ("end ", "end  "),
                         ("player0", "play er"), ("player0", "a\tb"), ("player0", "x" * 25),
                         ("noitems", "no"), ("seat 2", "seat 1"), ("sign 2", "sign 3"),
                         ("sign 2", "sign 1"),
                         (KEYS[0], KEYS[1]), (KEYS[0], KEYS[0].upper()), ("stay", "went"),
                         ("50000", "5_0000"), (" 2\njudge", " 3\njudge")):
            with self.assertRaisesRegex(ValueError, "not written", msg=new):
                gibo.parse(text.replace(old, new))
        gibo.parse(text.replace("player0", "안녕하세요"))

    def test_who_has_not_signed(self):
        record = game()
        record.seats[0].sign = record.seal = ""
        with self.assertRaisesRegex(ValueError, "player0 has not signed"):
            gibo.read(record.write())
        record.write(SEEDS[JUDGE])
        self.assertEqual(gibo.read(record.text), record)
        self.assertEqual(record.id, game().id)
        with self.assertRaisesRegex(ValueError, "judge has not sealed"):
            gibo.read(record.text.replace(" stay T0", " left T0").replace(" stay I0", " left I0"))

    def test_moves_are_played_again(self):
        with self.assertRaisesRegex(ValueError, "no bag has that piece"):
            gibo.read(game(moves="I0a1I0e1").text)
        with self.assertRaisesRegex(ValueError, "give 0 lines"):
            gibo.read(game(lines=1).text)
        with self.assertRaisesRegex(ValueError, "not written"):
            gibo.read(game(mode="items").text)
        gibo.read(game(mode="items", moves="-", lines=1).text)

    def test_a_deed(self):
        deed = gibo.Record("deed", 1798776600, KEYS[JUDGE], [
            gibo.Seat(1, 0, KEYS[0], "-", "mino")], deed="buy PF0HT10004D003 1 안녕")
        sign(deed)
        self.assertEqual(gibo.read(deed.text), deed)
        deed.write(SEEDS[JUDGE])
        self.assertEqual(gibo.read(deed.text), deed)
        with self.assertRaises(ValueError):
            gibo.read(deed.text.replace("003 1", "003 9"))

    def test_the_order_in_which_records_come_does_not_matter(self):
        whole, other = game(), game(1798776700, "items", 3, "-")
        opening = game(1798776700, "items", 3, "-")
        opening.seal = ""
        opening.write()
        lies = [game(1798776700, "items", 3, "-", lines=lines) for lines in (1, 2)]
        records, dice, books = [whole, opening, other, other, *lies], random.Random(1), set()
        for _ in range(20):
            dice.shuffle(records)
            merged = gibo.merge([*gibo.merge(records[:3]), *records[3:]])
            books.add(gibo.join(merged))
            self.assertEqual(gibo.disputed(merged), {other.id})
        self.assertEqual(len(books), 1)
        self.assertEqual(len(merged), 3)        # one game, and two ends of the other
        self.assertEqual(gibo.split(books.pop()), [record.text for record in merged])

    def test_a_day_begins_at_six_in_seoul(self):
        self.assertEqual([gibo.day(1798750799), gibo.day(1798750800)], ["2026-12-31", "2027-01-01"])

    def test_whom_to_trust(self):
        self.assertEqual(gibo.judges(f"{KEYS[0]} home\n# {KEYS[1]}\n{KEYS[2]}\n"),
                         {KEYS[0], KEYS[2]})


class Gold(unittest.TestCase):
    def test_a_day_cannot_be_changed_any_more(self):
        games = [game(1798776635 + n, "items", moves="-") for n in range(3)]
        first = gold.cast(SEEDS[JUDGE], "2026-12-31", "", games)
        block = gold.cast(SEEDS[JUDGE], "2027-01-01", first, games)
        self.assertEqual(gold.assay(first, "", games), (0, []))
        self.assertEqual(gold.assay(block, first, [*games, game()]), (3, []))
        changed = game(1798776636, "items", moves="-", lines=1)
        self.assertEqual(len(gold.assay(block, first, [games[0], changed])[1]), 2)
        for wrong in (block.replace("2027", "2028"), block + "\n", ""):
            with self.assertRaisesRegex(ValueError, "seal"):
                gold.assay(wrong, first, games)
        with self.assertRaisesRegex(ValueError, "follow"):
            gold.assay(block, "", games)


class Program(unittest.TestCase):
    def test_files(self):
        with tempfile.TemporaryDirectory() as place:
            key, records = f"{place}/key", Path(place, "records")
            gibo.make_key(key)
            self.assertEqual(Path(key).stat().st_mode & 0o77, 0)
            self.assertRegex(gibo.public(gibo.read_key(key)), gibo.KEY)
            with self.assertRaises(FileExistsError):
                gibo.make_key(key)
            records.write_text(gibo.join([game(), game()]))
            self.assertFalse(program.run(["check", str(records)]))
            records.write_text(gibo.join([game()]).replace("50000", "50001"))
            self.assertTrue(program.run(["check", str(records)]))


class Ed25519(unittest.TestCase):
    def test_the_examples_of_rfc_8032(self):
        for seed, key, data, signature in (line.split("|") for line in (
                "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60|"
                "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a||"
                "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bac"
                "c61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
                "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb|"
                "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c|72|"
                "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e"
                "458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
                "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7|"
                "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025|af82|"
                "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290"
                "ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")):
            seed, key, data, signature = map(bytes.fromhex, (seed, key, data, signature))
            self.assertEqual(ed25519.public(seed), key)
            self.assertEqual(ed25519.sign(seed, data), signature)
            self.assertTrue(ed25519.signed(key, data, signature))
            self.assertFalse(ed25519.signed(key, data + b"x", signature))
            more = int.from_bytes(signature[32:], "little") + ed25519.L     # the same number
            again = signature[:32] + more.to_bytes(32, "little")
            self.assertFalse(ed25519.signed(key, data, again))

    def test_what_is_no_key(self):
        self.assertIsNone(ed25519.read((2).to_bytes(32, "little")))             # not on the curve
        self.assertIsNone(ed25519.read((ed25519.P + 1).to_bytes(32, "little"))) # 1 in another way
        self.assertEqual(ed25519.read((1).to_bytes(32, "little")), ed25519.ZERO)


if __name__ == "__main__":
    unittest.main()
