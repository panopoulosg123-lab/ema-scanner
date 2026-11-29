"""Bounded, process-local protection for expensive UI operations."""
from collections import Counter, deque
from threading import Lock
from time import monotonic

class SecurityEngine:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.last = {}
        self.active = False
        self.events = deque(maxlen=100)
        self.counts = Counter()

    def record(self, kind):
        self.counts[kind] += 1
        self.events.append(kind)

    def acquire(self, action, cooldown=60):
        if action not in ("scan", "refresh"):
            raise ValueError("Unknown action")
        with self.lock:
            now = self.clock()
            if (action == "scan" and self.active) or now - self.last.get(action, float("-inf")) < cooldown:
                self.record(action + "_limited")
                return False
            self.last[action] = now
            if action == "scan":
                self.active = True
            self.record(action + "_allowed")
            return True

    def release_scan(self):
        with self.lock:
            self.active = False

    def snapshot(self):
        with self.lock:
            return dict(self.counts), list(self.events)
