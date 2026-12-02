"""Tkinter application shell and assistant process wiring."""

import asyncio
import json
import queue
import sys
import threading
import time
import tkinter as tk
from types import SimpleNamespace
from pathlib import Path
from tkinter.scrolledtext import ScrolledText

from kit.core.controller import AssistantController
from kit.dashboard import BG, CYAN, MUTED, animate_core, memory_panel, panel, status_tiles, update_clock
from kit.integrations.weather import get_local_weather


def _run_assistant(controller_holder):
    try:
        controller = AssistantController()
        controller_holder["controller"] = controller
        asyncio.run(controller.run())
    except asyncio.CancelledError:
        print("[SYSTEM]: Shutting down...")
    except Exception as error:
        print(f"[ERROR] Assistant stopped: {error}")


def _append_transcript(output, speaker, text):
    if not text.strip():
        return
    output.configure(state=tk.NORMAL)
    output.insert(tk.END, f"{speaker}\n", "speaker")
    output.insert(tk.END, f"{text.strip()}\n\n", "transcript")
    output.see(tk.END)
    output.configure(state=tk.DISABLED)


def _refresh_weather(root, footer):
    def fetch():
        try:
            memory_path = Path(__file__).resolve().parents[1] / "memory" / "long_term.json"
            memories = json.loads(memory_path.read_text(encoding="utf-8"))
            location = memories.get("identity", {}).get("address", "")
            if not location:
                raise ValueError("No saved location")
            root.after(0, lambda: footer.location_value.configure(text=location))
            conditions = get_local_weather(location)
            text = f"{conditions['temperature']}°  {conditions['condition']}"
            root.after(0, lambda: footer.weather_value.configure(text=text))
            root.after(0, lambda: footer.location_value.configure(text=conditions["location"]))
        except Exception:
            root.after(0, lambda: footer.weather_value.configure(text="Weather unavailable"))
            root.after(0, lambda: footer.location_value.configure(text="Location unavailable"))
    threading.Thread(target=fetch, daemon=True).start()


def _drain_output(root, output, output_queue, parser):
    while True:
        try:
            text = output_queue.get_nowait()
        except queue.Empty:
            break
        parser["buffer"] += text
        while "\n" in parser["buffer"]:
            line, parser["buffer"] = parser["buffer"].split("\n", 1)
            line = line.strip()
            if line.startswith("[YOU]:"):
                _append_transcript(output, "YOU", line.partition(":")[2])
            elif line.startswith("[KIT]:"):
                parser["speaker"] = "KIT"
                parser["speech"] = line.partition(":")[2].strip()
            elif parser.get("speaker") == "KIT" and not line.startswith("["):
                if line:
                    parser["speech"] += " " + line
                else:
                    _append_transcript(output, "KIT", parser.get("speech", ""))
                    parser["speaker"] = None
                    parser["speech"] = ""
            elif line.startswith("["):
                # System, state, warning, and diagnostic output never belongs
                # in the live conversation transcript.
                continue
    root.after(50, _drain_output, root, output, output_queue, parser)


def run_ui():
    root = tk.Tk()
    root.title("KIT")
    root.configure(bg=BG)
    root.attributes("-fullscreen", True)
    root.bind("<Escape>", lambda _event: root.attributes("-fullscreen", False))
    root.grid_rowconfigure(1, weight=1)
    root.grid_columnconfigure(1, weight=3)
    root.grid_columnconfigure(0, weight=1)
    root.grid_columnconfigure(2, weight=1)

    header = tk.Frame(root, bg=BG)
    header.grid(row=0, column=0, columnspan=3, sticky="ew", padx=16, pady=(10, 8))
    header.grid_columnconfigure(0, weight=1)
    header.grid_columnconfigure(1, weight=1)
    header.grid_columnconfigure(2, weight=1)
    tk.Label(header, text="SYSTEM STATUS  •  OPTIMAL", bg=BG, fg=CYAN, font=("Helvetica", 9, "bold")).grid(row=0, column=0, sticky="w")
    clock = tk.Frame(header, bg=BG)
    clock.grid(row=0, column=1)
    date_label = tk.Label(clock, bg=BG, fg="#c5e8ff", font=("Helvetica", 9))
    date_label.pack()
    time_label = tk.Label(clock, bg=BG, fg=CYAN, font=("Helvetica", 19, "bold"))
    time_label.pack()

    memories = memory_panel(root)
    memories.grid(row=1, column=0, sticky="nsew", padx=(12, 8), pady=(0, 10))

    center = tk.Frame(root, bg=BG)
    center.grid(row=1, column=1, sticky="nsew", padx=5, pady=(0, 10))
    center.grid_rowconfigure(0, weight=1)
    center.grid_columnconfigure(0, weight=1)
    core_panel = tk.Frame(center, bg="#07172b", highlightbackground="#1d557d", highlightthickness=1, padx=2, pady=2)
    core_panel.grid(row=0, column=0, sticky="nsew")
    canvas = tk.Canvas(core_panel, bg="#07172b", highlightthickness=0)
    canvas.pack(fill=tk.BOTH, expand=True)

    console_panel = panel(root, "LIVE TRANSCRIPTION")
    console_panel.grid(row=1, column=2, sticky="nsew", padx=(5, 12), pady=(0, 10))
    console_panel.configure(width=310)
    console_panel.grid_propagate(False)
    output = ScrolledText(console_panel, wrap=tk.WORD, state=tk.DISABLED, bg="#07172a", fg="#c4ddf5", insertbackground=CYAN, relief=tk.FLAT, borderwidth=0, font=("Menlo", 10), padx=10, pady=10)
    output.tag_configure("speaker", foreground=CYAN, font=("Helvetica", 9, "bold"), spacing1=8)
    output.tag_configure("transcript", foreground="#d7eaff", font=("Helvetica", 10), spacing3=7)
    output.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    footer = status_tiles(root)
    footer.grid(row=2, column=0, columnspan=3, sticky="w", padx=14, pady=(0, 10))
    _refresh_weather(root, footer)

    output_queue = queue.Queue()
    def write_output(text):
        output_queue.put(text)
        return len(text)

    stream = SimpleNamespace(write=write_output, flush=lambda: None)
    sys.stdout = sys.stderr = stream
    controller_holder = {}
    threading.Thread(target=_run_assistant, args=(controller_holder,), daemon=True).start()
    root.after(50, _drain_output, root, output, output_queue, {"buffer": "", "speaker": None, "speech": ""})
    root.after(40, animate_core, root, canvas, controller_holder, time.monotonic())
    root.after(0, update_clock, root, date_label, time_label)
    root.mainloop()
