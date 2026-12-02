"""Reusable visual components for Kit's dashboard."""

import math
import json
import time
import tkinter as tk
from pathlib import Path
from tkinter.scrolledtext import ScrolledText

from kit.core.states import State

BG = "#040d1c"
PANEL = "#08172b"
CYAN = "#62e5ff"
MUTED = "#78a8cc"


def panel(parent, title):
    frame = tk.Frame(parent, bg=PANEL, highlightbackground="#123c66", highlightthickness=1)
    tk.Label(frame, text=title, bg=PANEL, fg=CYAN, font=("Helvetica", 11, "bold")).pack(
        anchor="w", padx=14, pady=(12, 8)
    )
    return frame


def memory_panel(parent):
    frame = panel(parent, "MEMORY ARCHIVE")
    tk.Label(frame, text="PERSONAL CONTEXT  ·  LIVE", bg=PANEL, fg=MUTED, font=("Helvetica", 8, "bold")).pack(anchor="w", padx=14, pady=(0, 8))
    box = ScrolledText(frame, wrap=tk.WORD, state=tk.DISABLED, bg="#061225", fg="#c5e8ff", insertbackground=CYAN, relief=tk.FLAT, borderwidth=0, font=("Helvetica", 10), padx=10, pady=10)
    box.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
    box.tag_configure("category", foreground=CYAN, font=("Helvetica", 9, "bold"), spacing1=10, spacing3=4)
    box.tag_configure("key", foreground="#83bce2", font=("Helvetica", 9, "bold"))
    box.tag_configure("value", foreground="#e0efff", font=("Helvetica", 10), lmargin1=8, lmargin2=8, spacing3=7)
    def refresh():
        path = Path(__file__).resolve().parents[1] / "memory" / "long_term.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        box.configure(state=tk.NORMAL)
        box.delete("1.0", tk.END)
        count = 0
        for category, entries in data.items():
            if not entries:
                continue
            box.insert(tk.END, category.replace("_", " ").upper() + "\n", "category")
            for key, value in entries.items():
                count += 1
                box.insert(tk.END, key.replace("_", " ").title() + "\n", "key")
                box.insert(tk.END, f"{value}\n", "value")
        if not count:
            box.insert(tk.END, "No saved memories yet.", "value")
        box.configure(state=tk.DISABLED)
        frame.after(3000, refresh)
    refresh()
    return frame


def status_tiles(parent):
    strip = tk.Frame(parent, bg=BG)
    strip.weather_value = None
    for title, value in (("⌖  LOCATION", "Finding location…"), ("☼  WEATHER", "Checking conditions…"), ("⌁  NETWORK", "Connected")):
        tile = tk.Frame(strip, bg=PANEL, highlightbackground="#123c66", highlightthickness=1, padx=12, pady=7)
        tile.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(tile, text=title, bg=PANEL, fg=MUTED, font=("Helvetica", 8, "bold")).pack(anchor="w")
        value_label = tk.Label(tile, text=value, bg=PANEL, fg="#d8f8ff", font=("Helvetica", 9))
        value_label.pack(anchor="w", pady=(3, 0))
        if title.startswith("☼"):
            strip.weather_value = value_label
        elif title.startswith("⌖"):
            strip.location_value = value_label
    return strip


def animate_core(root, canvas, controller_holder, started_at):
    canvas.delete("all")
    width, height = canvas.winfo_width(), canvas.winfo_height()
    cx, cy = width / 2, height / 2
    controller = controller_holder.get("controller")
    state = controller.state_manager.get_state() if controller is not None else State.RESTING
    speaking = state == State.SPEAKING
    state_labels = {
        State.RESTING: "STANDBY",
        State.LISTENING: "LISTENING",
        State.THINKING: "THINKING",
        State.SPEAKING: "SPEAKING",
        State.INTERRUPTED: "INTERRUPTED",
        State.EXECUTING_SKILL: "WORKING",
        State.ERROR: "ERROR",
    }
    phase = time.monotonic() - started_at
    pulse = (1 + math.sin(phase * (5 if speaking else 1.2))) / 2
    radius = min(width, height) * (0.16 + (0.035 * pulse if speaking else 0))
    for ring, color in enumerate(("#28d9ff", "#1684e8", "#1453a5", "#12366d")):
        expansion = ring * (12 + pulse * 8)
        canvas.create_oval(cx-radius-expansion, cy-radius-expansion, cx+radius+expansion, cy+radius+expansion, outline=color, width=2 if ring == 0 else 1)
    canvas.create_oval(cx-radius*.76, cy-radius*.76, cx+radius*.76, cy+radius*.76, fill="#071a36", outline=CYAN, width=2)
    canvas.create_text(cx, cy, text="KIT", fill="#d8f8ff", font=("Helvetica", max(18, int(radius*.30)), "bold"))
    canvas.create_text(cx, cy+radius+46, text=state_labels.get(state, "STANDBY"), fill="#62baff", font=("Helvetica", 11, "bold"))
    root.after(40, animate_core, root, canvas, controller_holder, started_at)


def update_clock(root, date_label, time_label):
    now = time.localtime()
    date_label.configure(text=time.strftime("%A, %d %B %Y", now))
    time_label.configure(text=time.strftime("%I:%M:%S %p", now))
    root.after(1000, update_clock, root, date_label, time_label)
