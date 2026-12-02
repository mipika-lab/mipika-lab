import unittest
from parse_racer_sex import parse_racer_sex, combine_snapshots, composition

def row(reg, sex):
    return reg.encode() + b" " * 44 + sex.encode() + b" " * 367

class RacerSexTests(unittest.TestCase):
    def test_positions(self):
        roster = parse_racer_sex(row("5264", "2")+b"\r\n"+row("3415", "1")+b"\r\n")
        self.assertEqual(roster, {"5264":2,"3415":1})
        self.assertEqual(composition(["5264","3415"], roster), "mixed")
        self.assertEqual(composition(["5264"], roster), "women")
        self.assertEqual(composition(["3415"], roster), "men")
        self.assertIsNone(composition(["5264","9999"], roster))
    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_racer_sex(row("5264", "3"))
        with self.assertRaises(ValueError):
            parse_racer_sex(row("5264", "2")[:-1])
        with self.assertRaises(ValueError):
            combine_snapshots([row("5264", "2"),row("5264", "1")])

if __name__ == "__main__":
    unittest.main()
