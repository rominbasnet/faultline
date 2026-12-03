import unittest
from datetime import timedelta

from app.clean import clean
from app.demo import features


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.feature = features(1700000000000)[0]

    def test_timestamps_are_utc(self):
        self.assertEqual(clean(self.feature)[-1].utcoffset(), timedelta(0))

    def test_negative_magnitude_and_depth(self):
        self.feature["properties"]["mag"] = -0.5
        self.feature["geometry"]["coordinates"][2] = -1.2
        row = clean(self.feature)
        self.assertEqual((row[2], row[5]), (-0.5, -1.2))

    def test_unmeasured_magnitude_and_place(self):
        self.feature["properties"].update(mag=None, place=None)
        self.assertEqual(clean(self.feature)[1:3], ("Unknown location", None))

    def test_skips_other_event_types(self):
        self.feature["properties"]["type"] = "quarry blast"
        self.assertIsNone(clean(self.feature))

    def test_invalid_coordinates(self):
        for coord in ([0, 100, 0], [True, 1, 0], [0, 0, float("nan")], [0, 0]):
            with self.subTest(coord=coord), self.assertRaises(ValueError):
                self.feature["geometry"]["coordinates"] = coord
                clean(self.feature)

    def test_collapses_whitespace(self):
        self.feature["properties"]["place"] = "  Gulf   of Alaska "
        self.assertEqual(clean(self.feature)[1], "Gulf of Alaska")

    def test_repeatable_demo(self):
        batch = features(1700000000000)
        self.assertEqual(batch, features(1700000000000))
        self.assertEqual(len({clean(x)[0] for x in batch}), 72)
