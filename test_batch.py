import unittest
from datetime import datetime, timezone, timedelta
from batch import decide


class WindowTests(unittest.TestCase):
    def test_window(self):
        now = datetime(2030, 1, 1, tzinfo=timezone.utc)
        reset = now + timedelta(minutes=12)
        end = str(int(reset.timestamp()))
        new = (reset + timedelta(hours=5)).isoformat()
        first = decide({}, "start", now, "97", end)
        self.assertTrue(first["active"])
        paused = decide(first, "check", now, "97.01", end)
        self.assertFalse(paused["active"])
        for when, used, value in [(now, "0", new), (reset, "0", end),
                                  (reset, "98", new), (reset, None, None),
                                  (reset, "NaN", new), (reset, "0", "bad")]:
            self.assertFalse(decide(paused, "start", when, used, value)["active"])
        self.assertTrue(decide(paused, "start", reset, "97", new)["active"])
        self.assertFalse(decide(first, "check", reset, "1", new)["active"])
        self.assertFalse(decide(first, "check", now)["active"])
