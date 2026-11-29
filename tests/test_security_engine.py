import unittest
from security_engine import SecurityEngine

class GuardTests(unittest.TestCase):
    def test_scan_lock_and_cooldown(self):
        t = [0]
        g = SecurityEngine(lambda: t[0])
        self.assertTrue(g.acquire("scan", 900))
        t[0] = 901
        self.assertFalse(g.acquire("scan", 900))
        g.release_scan()
        self.assertTrue(g.acquire("scan", 900))
        g.release_scan()
        self.assertFalse(g.acquire("scan", 900))

    def test_alert_and_bounded_events(self):
        g = SecurityEngine(lambda: 0)
        for _ in range(150):
            g.decoy()
        self.assertEqual(len(g.snapshot()[1]), 100)
        self.assertTrue(g.alert_due())
        self.assertFalse(g.alert_due())

if __name__ == "__main__":
    unittest.main()
