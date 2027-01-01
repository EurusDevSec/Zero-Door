"""Reading the ingress access log and reporting what a detector finds in it. Shared by gaia/http_flood.py and gaia/sqli_log.py.

A subclass says which lines count (observe) and which events to report (found). A report whose outcome is unknown is
sent again as the same envelope.
"""
from collections import deque
import logging
import threading
import time

from event_pipeline.client import permanent

logger = logging.getLogger("gaia-ingress-log")


class IngressLogObserver:
    def __init__(self, client, api, config, clock=time.time):
        self.client, self.api, self.config, self.clock = client, api, config, clock
        self.lock, self.stop = threading.Lock(), threading.Event()
        self.waiting, self.threads = deque(), []
        self.state = {"log": "CONNECTING", "reported": 0, "last_error": None}

    def observe(self, line):
        raise NotImplementedError

    def found(self):
        raise NotImplementedError

    def start(self):
        for target in (self.read_loop, self.publish_loop):
            thread = threading.Thread(target=target, daemon=True)
            self.threads.append(thread)
            thread.start()

    def close(self):
        self.stop.set()
        self.threads and self.threads[1].join(12)  # the reader may sit in a blocking read; it is a daemon

    def read_loop(self):
        while not self.stop.is_set():
            try:
                for line in self.api.follow_log(self.config["namespace"], self.config["pod"], lambda: self.state.update(log="OPEN")):
                    self.observe(line)
                    if self.stop.is_set():
                        return
            except Exception as error:
                if not isinstance(error, TimeoutError):  # a quiet log is not an error
                    self.state.update(last_error=type(error).__name__)
                    logger.error("Ingress log unavailable: %s", error)
            self.state.update(log="CONNECTING")
            self.stop.wait(0.5)

    def publish_loop(self):
        while not self.stop.wait(0.5):
            try:
                self.tick()
            except Exception as error:
                self.state.update(last_error=type(error).__name__)
                logger.error("Detection not recorded: %s", type(error).__name__)

    def tick(self):
        self.waiting.extend(self.found())
        while self.waiting:
            try:
                self.client.publish(self.waiting[0])  # an unknown outcome keeps the same envelope for the next tick
            except Exception as error:
                if permanent(error):
                    self.waiting.popleft()
                raise
            event = self.waiting.popleft()
            self.state["reported"] += 1
            logger.warning("Reported: %s", event["payload"]["description"])
