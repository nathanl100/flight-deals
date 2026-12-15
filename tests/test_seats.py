import unittest

from flightdeals import seats


class Seats(unittest.TestCase):
    def setUp(self):
        seats.KNOWN.clear()

    def test_google_labels(self):
        self.assertEqual(seats.from_google(["Lie flat seat", "Wi-Fi"]), "flat")
        self.assertEqual(seats.from_google(["Extra reclining seat"]), "recliner+")
        self.assertEqual(seats.from_google(["Standard recliner seat"]), "recliner")
        # Avianca narrowbody "business": only a legroom figure, no seat feature
        self.assertEqual(seats.from_google(["Average legroom (33 in)", "In-seat power"]), "basic")

    def test_guesses(self):
        self.assertEqual(seats.guess("AM 646", "Boeing 787-8"), "flat")
        self.assertEqual(seats.guess("AV428", "Airbus A320"), "basic")
        self.assertEqual(seats.guess("AS1451", "Boeing 737 MAX 8"), "recliner")

    def test_known_label_beats_guess_and_comfort_is_weighted(self):
        seats.KNOWN["AM19"] = "recliner+"
        seat, detail, comfort = seats.summarize([("AM19", "7s8", 375), ("AM646", "Boeing 787-8", 245)])
        self.assertEqual(seat, "recliner+")                 # longest flight
        self.assertIn("lie-flat", detail)
        self.assertTrue(1.0 < comfort < 1.15)               # between recliner+ and flat


if __name__ == "__main__":
    unittest.main()
