"""Cross-platform system output volume control."""

import platform
import subprocess


def change_volume(action, amount):
    if action not in {"increase", "decrease"}:
        raise ValueError("Action must be increase or decrease")
    system = platform.system()
    if amount is None:
        amount = 6 if system == "Darwin" else 2
    amount = max(1, min(100, int(amount)))
    if system == "Darwin":
        delta = amount if action == "increase" else -amount
        script = f"""
            set currentVolume to output volume of (get volume settings)
            set newVolume to currentVolume + ({delta})
            if newVolume > 100 then set newVolume to 100
            if newVolume < 0 then set newVolume to 0
            set volume output volume newVolume
        """
        subprocess.run(["osascript", "-e", script], check=True, capture_output=True, text=True)
    elif system == "Windows":
        delta = amount if action == "increase" else -amount
        key = 0xAF if delta > 0 else 0xAE
        presses = min(50, max(0, round(abs(delta) / 2)))
        script = (
            "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; "
            "public class K { [DllImport(\"user32.dll\")] public static extern void keybd_event(byte bVk, byte bScan, int dwFlags, int dwExtraInfo); }'; "
            f"1..{presses} | ForEach-Object {{ [K]::keybd_event({key},0,0,0); [K]::keybd_event({key},0,2,0); Start-Sleep -Milliseconds 30 }}"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True, capture_output=True, text=True)
    else:
        raise RuntimeError(f"Volume control is not supported on {system}")
    return {"success": True, "action": action, "amount_percent": amount, "platform": system}


def register(manager):
    manager.register_tool(
        "change_volume",
        change_volume,
        "Increase or decrease system output volume on macOS or Windows by the specified percentage points.",
        {"type": "OBJECT", "properties": {"action": {"type": "STRING", "enum": ["increase", "decrease"]}, "amount": {"type": "INTEGER", "description": "Optional percentage points, from 1 to 100. Omit when no amount was specified."}}, "required": ["action"]},
    )
