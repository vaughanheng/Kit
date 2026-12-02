"""Persistent reminder and alarm scheduler, independent of Gemini sessions."""

import json
import threading
import time
from datetime import datetime
from pathlib import Path



class NotificationScheduler:
    def __init__(self, wake_word):
        self.wake_word = wake_word
        self.path = Path(__file__).resolve().parents[2] / "data" / "notifications.json"
        self.lock = threading.Lock()
        self.stopped_alarm = threading.Event()
        self.items = self._load()
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def _load(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, indent=2), encoding="utf-8")

    def schedule(self, kind, when, message):
        due = datetime.fromisoformat(when)
        if due.timestamp() <= time.time():
            raise ValueError("The scheduled time must be in the future")
        item = {"kind": kind, "when": when, "message": message}
        with self.lock:
            self.items.append(item)
            self._save()
        return {"scheduled": True, **item}

    def _run(self):
        while True:
            due = []
            with self.lock:
                remaining = []
                for item in self.items:
                    try:
                        is_due = datetime.fromisoformat(item["when"]).timestamp() <= time.time()
                    except (ValueError, KeyError):
                        is_due = True
                    (due if is_due else remaining).append(item)
                if due:
                    self.items = remaining
                    self._save()
            for item in due:
                if item.get("kind") == "alarm":
                    self._alarm()
                else:
                    self._speak(item.get("message", "Reminder"))
            time.sleep(1)

    @staticmethod
    def _speak(message):
        import subprocess
        subprocess.Popen(["say", f"Sir, reminder: {message}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _alarm(self):
        self.stopped_alarm.clear()
        try:
            self.wake_word.listen_while_alarm(self.stopped_alarm)
        except Exception as error:
            print(f"[ALARM] Alarm audio or wake word detection failed: {error}")
