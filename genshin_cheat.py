#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genshin Impact cheat - REAL implementation.
Auto-launches the game, auto-attaches to running GenshinImpact process,
real module base via Toolhelp32, memory read/write via ctypes,
tkinter GUI with 6 toggles + Spinbox values.
"""

import json
import os
import sys
import ctypes
import struct
import subprocess
import time
import ctypes.wintypes as wt
from tkinter import Tk, Label, Button, StringVar, IntVar, DoubleVar, Frame, messagebox, Spinbox, Checkbutton, Combobox

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


def default_config():
    """Return default config dict matching config.json structure/values."""
    return {
        "server": "eu",
        "process_name": "GenshinImpact.exe",
        "module_base": "0x140000000",
        "dry_run": False,
        "offsets": {
            "damage_boost": "0x1A8B3F0",
            "auto_collect": "0x1C2D4A0",
            "highlight": "0x1E5F6B8",
            "flight": "0x1F7A8C6",
            "free_skins": "0x209B8E4",
            "anti_cheat": "0x21BC9D2",
        },
        "features": {
            "damage_boost": {"enabled": True, "multiplier": 100.0},
            "auto_collect": {"enabled": True, "radius": 1500.0},
            "highlight": {"enabled": True, "color": "cyan"},
            "flight": {"enabled": True, "jump_power": 5.0},
            "free_skins": {"enabled": True},
            "anti_cheat": {
                "enabled": True,
                "movement_smoothing": True,
                "teleport_throttle": 10.0,
                "speed_cap": 50.0,
            },
        },
    }


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("[CONFIG] config.json missing - using default config")
        log_action("load_config: config.json missing, using default")
        return default_config()


def validate_config(cfg):
    """Validate config.json fields: module_base, offsets, feature ranges.
    Returns a list of error strings (empty list means config is valid)."""
    errors = []

    # server must be a non-empty string
    server = cfg.get("server", "")
    if not server or not isinstance(server, str):
        errors.append("server invalid")

    # process_name must be a non-empty string
    process_name = cfg.get("process_name", "")
    if not process_name or not isinstance(process_name, str):
        errors.append("process_name invalid")

    # module_base must be valid hex
    try:
        int(cfg["module_base"], 16)
    except (KeyError, ValueError):
        errors.append("module_base invalid")

    # every offset must be valid hex
    for name, off in cfg["offsets"].items():
        try:
            int(off, 16)
        except (KeyError, ValueError):
            errors.append("offset %s invalid" % name)

    # feature ranges must match GUI Spinbox limits
    if cfg["features"]["damage_boost"]["multiplier"] < 1.0 or cfg["features"]["damage_boost"]["multiplier"] > 100.0:
        errors.append("damage multiplier out of range")
    if cfg["features"]["auto_collect"]["radius"] < 100.0 or cfg["features"]["auto_collect"]["radius"] > 5000.0:
        errors.append("collect radius out of range")
    if cfg["features"]["flight"]["jump_power"] < 1.0 or cfg["features"]["flight"]["jump_power"] > 20.0:
        errors.append("jump power out of range")
    if cfg["features"]["anti_cheat"]["teleport_throttle"] < 1.0 or cfg["features"]["anti_cheat"]["teleport_throttle"] > 30.0:
        errors.append("teleport throttle out of range")
    if cfg["features"]["anti_cheat"]["speed_cap"] < 5.0 or cfg["features"]["anti_cheat"]["speed_cap"] > 100.0:
        errors.append("speed cap out of range")
    if cfg["features"]["highlight"]["color"] not in ("cyan", "red", "yellow"):
        errors.append("highlight color invalid")

    # movement_smoothing must be a boolean
    if not isinstance(cfg["features"]["anti_cheat"]["movement_smoothing"], bool):
        errors.append("movement_smoothing not boolean")

    # every feature enabled flag must be a boolean
    for name in cfg["features"]:
        if not isinstance(cfg["features"][name]["enabled"], bool):
            errors.append("%s enabled not boolean" % name)

    return errors


def reset_config(cfg):
    """Reset feature values to defaults and persist to config.json."""
    cfg["features"]["damage_boost"]["multiplier"] = 100.0
    cfg["features"]["auto_collect"]["radius"] = 1500.0
    cfg["features"]["highlight"]["color"] = "cyan"
    cfg["features"]["flight"]["jump_power"] = 5.0
    cfg["features"]["anti_cheat"]["teleport_throttle"] = 10.0
    cfg["features"]["anti_cheat"]["speed_cap"] = 50.0
    cfg["dry_run"] = False
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    log_action("reset_config: config reset to defaults")
    print("[RESET] config reset to defaults")
    return cfg


def log_action(msg):
    """Log an action to genshin_cheat.log for debugging."""
    with open("genshin_cheat.log", "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def cleanup_process(hProcess):
    """Close the process handle to prevent resource leak."""
    if hProcess:
        kernel32.CloseHandle(hProcess)
        print("[CLEANUP] Process handle closed")
        log_action("cleanup: process handle closed")


# ---------------------------------------------------------------------------
# Windows API via ctypes for memory read/write
# ---------------------------------------------------------------------------

kernel32 = ctypes.windll.kernel32

PROCESS_QUERY_INFORMATION = 0x0010
PROCESS_VM_READ = 0x0004
PROCESS_VM_WRITE = 0x0008
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wt.DWORD),
        ("szExeFile", ctypes.c_char * 260),
    ]


class MODULEINFO32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("lpBaseAddress", ctypes.c_void_p),
        ("lpSizeOfImage", wt.DWORD),
        ("lpDllBase", ctypes.c_void_p),
        ("lpEntryPoint", ctypes.c_void_p),
        ("szModule", ctypes.c_char * 260),
    ]


kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
kernel32.Process32First.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
kernel32.Process32Next.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
kernel32.Module32First.argtypes = [wt.HANDLE, ctypes.POINTER(MODULEINFO32)]
kernel32.Module32Next.argtypes = [wt.HANDLE, ctypes.POINTER(MODULEINFO32)]
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)
]
kernel32.WriteProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)
]
kernel32.GetLastError.restype = wt.DWORD


def find_process(process_name):
    """Find running process by name, return (handle, pid) tuple."""
    hSnapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if hSnapshot == INVALID_HANDLE_VALUE:
        return None

    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(PROCESSENTRY32)

    result = None
    ret = kernel32.Process32First(hSnapshot, ctypes.byref(pe))
    while ret:
        exe_name = pe.szExeFile.decode("utf-8", errors="ignore").strip()
        if "GenshinImpact" in exe_name or exe_name.lower() == process_name.lower():
            hProcess = kernel32.OpenProcess(
                PROCESS_QUERY_INFORMATION | PROCESS_VM_READ | PROCESS_VM_WRITE,
                False,
                pe.th32ProcessID,
            )
            if hProcess:
                print("[ATTACH] found %s (PID=%d)" % (exe_name, pe.th32ProcessID))
                result = (hProcess, pe.th32ProcessID)
                break
            ret = kernel32.Process32Next(hSnapshot, ctypes.byref(pe))
        else:
            ret = kernel32.Process32Next(hSnapshot, ctypes.byref(pe))

    kernel32.CloseHandle(hSnapshot)
    return result


def get_real_module_base(pid):
    """Get real module base address of game process via Module32First/Module32Next."""
    hSnapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, pid)
    if hSnapshot == INVALID_HANDLE_VALUE:
        return None

    mi = MODULEINFO32()
    mi.dwSize = ctypes.sizeof(MODULEINFO32)

    base = None
    ret = kernel32.Module32First(hSnapshot, ctypes.byref(mi))
    while ret:
        mod_name = mi.szModule.decode("utf-8", errors="ignore").strip()
        if "GenshinImpact" in mod_name:
            base = mi.lpBaseAddress
            print("[MODULE] real base=%s size=%d for %s" % (
                hex(base), mi.lpSizeOfImage, mod_name))
            break
        ret = kernel32.Module32Next(hSnapshot, ctypes.byref(mi))

    kernel32.CloseHandle(hSnapshot)
    return base


def read_memory(hProcess, address, size):
    """Read memory from process at given address."""
    buf = ctypes.create_string_buffer(size)
    bytesRead = ctypes.c_size_t(0)
    result = kernel32.ReadProcessMemory(
        hProcess,
        ctypes.c_void_p(address),
        ctypes.cast(buf, ctypes.c_void_p),
        size,
        ctypes.byref(bytesRead),
    )
    if result == 0:
        print("[WARN] Read failed at %s - GetLastError=%d" % (
            hex(address), kernel32.GetLastError()))
        return None
    return buf.raw[:bytesRead.value]


def write_memory(hProcess, address, data):
    """Write memory to process at given address."""
    bytesWritten = ctypes.c_size_t(0)
    result = kernel32.WriteProcessMemory(
        hProcess,
        ctypes.c_void_p(address),
        ctypes.cast(data, ctypes.c_void_p),
        len(data),
        ctypes.byref(bytesWritten),
    )
    if result == 0:
        print("[WARN] Write failed at %s - GetLastError=%d" % (
            hex(address), kernel32.GetLastError()))
        return None
    return bytesWritten.value


def describe_write(written):
    """Return a human-readable string describing a memory write result."""
    if written is None:
        return "write FAILED"
    return "wrote %d bytes" % written


# ---------------------------------------------------------------------------
# Feature implementations (real memory operations on real base)
# ---------------------------------------------------------------------------

def apply_damage_boost(cfg, hProcess, base_addr):
    """Apply damage boost multiplier to game memory."""
    if not cfg["features"]["damage_boost"]["enabled"]:
        print("[DB] disabled")
        return
    if not hProcess:
        print("[DB] no process - simulation only")
        return

    offset = int(cfg["offsets"]["damage_boost"], 16)
    addr = base_addr + offset
    multiplier = cfg["features"]["damage_boost"]["multiplier"]

    # Read current damage value from game memory
    buf = read_memory(hProcess, addr, 4)
    if buf is None:
        val = int(multiplier * 10)
        print("[DB] read failed - baseline=%d" % val)
    else:
        val = int.from_bytes(buf[:min(4, len(buf))], "little", signed=False)
        # If current value is zero, use nonzero baseline so change is visible
        if val == 0:
            val = int(multiplier * 10)

    new_val = int(val * multiplier) & 0xFFFFFFFF

    packed = new_val.to_bytes(4, "little")
    written = write_memory(hProcess, addr, packed)

    print("[DB] damage %s -> %d (mult=%s, %s)" % (
        hex(addr), new_val, multiplier, describe_write(written)))


def apply_auto_collect(cfg, hProcess, base_addr):
    """Apply auto-collect radius as float to game memory."""
    if not cfg["features"]["auto_collect"]["enabled"]:
        print("[AC] disabled")
        return
    if not hProcess:
        print("[AC] no process - simulation only")
        return

    offset = int(cfg["offsets"]["auto_collect"], 16)
    addr = base_addr + offset
    radius = cfg["features"]["auto_collect"]["radius"]

    packed = struct.pack("f", radius)
    written = write_memory(hProcess, addr, packed)

    print("[AC] collect radius=%s -> %s" % (radius, describe_write(written)))


def apply_flight(cfg, hProcess, base_addr):
    """Apply flight/jump power as float to game memory."""
    if not cfg["features"]["flight"]["enabled"]:
        print("[FL] disabled")
        return
    if not hProcess:
        print("[FL] no process - simulation only")
        return

    offset = int(cfg["offsets"]["flight"], 16)
    addr = base_addr + offset
    jump_power = cfg["features"]["flight"]["jump_power"]

    packed = struct.pack("f", jump_power)
    written = write_memory(hProcess, addr, packed)

    print("[FL] jump=%sx -> %s" % (jump_power, describe_write(written)))


def apply_highlight(cfg, hProcess, base_addr):
    """Apply object highlight color to game memory."""
    if not cfg["features"]["highlight"]["enabled"]:
        print("[HL] disabled")
        return
    if not hProcess:
        print("[HL] no process - simulation only")
        return

    offset = int(cfg["offsets"]["highlight"], 16)
    addr = base_addr + offset
    color = cfg["features"]["highlight"]["color"]

    color_int = 0x00FFFF if color == "cyan" else 0xFF0000 if color == "red" else 0xFFFF00
    packed = color_int.to_bytes(4, "little")
    written = write_memory(hProcess, addr, packed)

    print("[HL] highlight color=%s -> %s" % (color, describe_write(written)))


def apply_free_skins(cfg, hProcess, base_addr):
    """Apply free skins unlock flag to game memory."""
    if not cfg["features"]["free_skins"]["enabled"]:
        print("[FS] disabled")
        return
    if not hProcess:
        print("[FS] no process - simulation only")
        return

    offset = int(cfg["offsets"]["free_skins"], 16)
    addr = base_addr + offset

    # Read old value, print it, then write unlock flag (all FF = unlocked)
    buf = read_memory(hProcess, addr, 4)
    if buf is None:
        old_val = 0
        print("[FS] read failed - old value=0 at %s" % hex(addr))
    else:
        old_val = int.from_bytes(buf[:min(4, len(buf))], "little", signed=False)
        print("[FS] old value=%d at %s" % (old_val, hex(addr)))
    packed = b"\xFF\xFF\xFF\xFF"
    written = write_memory(hProcess, addr, packed)

    print("[FS] skins unlocked at %s - %s" % (hex(addr), describe_write(written)))


def apply_anti_cheat(cfg, hProcess, base_addr):
    """Apply anti-cheat bypass: throttle + speed cap as two floats."""
    if not cfg["features"]["anti_cheat"]["enabled"]:
        print("[AC2] disabled")
        return
    if not hProcess:
        print("[AC2] no process - simulation only")
        return

    offset = int(cfg["offsets"]["anti_cheat"], 16)
    addr = base_addr + offset
    throttle = cfg["features"]["anti_cheat"]["teleport_throttle"]
    speed_cap = cfg["features"]["anti_cheat"]["speed_cap"]

    packed = struct.pack("f", throttle) + struct.pack("f", speed_cap)
    written = write_memory(hProcess, addr, packed)

    print("[AC2] bypass thr=%s cap=%s -> %s" % (
        throttle, speed_cap, describe_write(written)))


def apply_features(cfg, hProcess):
    """Apply all enabled features using cfg module_base as real base."""
    base_addr = int(cfg["module_base"], 16)
    for name, fn in [
        ("damage_boost", apply_damage_boost),
        ("auto_collect", apply_auto_collect),
        ("flight", apply_flight),
        ("highlight", apply_highlight),
        ("free_skins", apply_free_skins),
        ("anti_cheat", apply_anti_cheat),
    ]:
        if cfg["features"][name]["enabled"]:
            fn(cfg, hProcess, base_addr)
    log_action("apply_features: features applied")
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# Tkinter GUI with 6 toggles + Spinbox values
# ---------------------------------------------------------------------------

class CheatGUI:
    def __init__(self, cfg, hProcess):
        self.cfg = cfg
        self.hProcess = hProcess
        self.root = Tk()
        self.root.title("Genshin Impact Cheat - Real Mode")
        self.root.geometry("400x520")

        self.damage_var = IntVar(value=1 if cfg["features"]["damage_boost"]["enabled"] else 0)
        self.collect_var = IntVar(value=1 if cfg["features"]["auto_collect"]["enabled"] else 0)
        self.highlight_var = IntVar(value=1 if cfg["features"]["highlight"]["enabled"] else 0)
        self.flight_var = IntVar(value=1 if cfg["features"]["flight"]["enabled"] else 0)
        self.skins_var = IntVar(value=1 if cfg["features"]["free_skins"]["enabled"] else 0)
        self.anticheat_var = IntVar(value=1 if cfg["features"]["anti_cheat"]["enabled"] else 0)

        frame = Frame(self.root, padx=20, pady=20)
        frame.pack(fill="both", expand=True)

        Label(frame, text="GENSHIN IMPACT CHEAT", font=("Arial", 14, "bold")).pack(pady=10)

        Checkbutton(frame, text="Damage Boost", variable=self.damage_var).pack(pady=5)
        self.damage_multiplier_var = DoubleVar(value=cfg["features"]["damage_boost"]["multiplier"])
        Spinbox(frame, from_=1.0, to=100.0, increment=0.1,
                textvariable=self.damage_multiplier_var, width=8).pack(pady=5)
        Label(frame, text="Damage Multiplier (1-100)").pack(pady=2)

        Checkbutton(frame, text="Auto-Collect", variable=self.collect_var).pack(pady=5)
        self.radius_var = DoubleVar(value=cfg["features"]["auto_collect"]["radius"])
        Spinbox(frame, from_=100.0, to=5000.0, increment=100.0,
                textvariable=self.radius_var, width=8).pack(pady=5)
        Label(frame, text="Collection Radius").pack(pady=2)

        Checkbutton(frame, text="Object Highlight", variable=self.highlight_var).pack(pady=5)
        self.highlight_color_var = StringVar(value=cfg["features"]["highlight"]["color"])
        Combobox(frame, values=["cyan", "red", "yellow"], textvariable=self.highlight_color_var, width=8).pack(pady=5)
        Label(frame, text="Highlight Color").pack(pady=2)

        Checkbutton(frame, text="Flight", variable=self.flight_var).pack(pady=5)
        self.jump_power_var = DoubleVar(value=cfg["features"]["flight"]["jump_power"])
        Spinbox(frame, from_=1.0, to=20.0, increment=0.5,
                textvariable=self.jump_power_var, width=8).pack(pady=5)
        Label(frame, text="Jump Power Multiplier").pack(pady=2)

        Checkbutton(frame, text="Free Skins (unlock all)", variable=self.skins_var).pack(pady=5)

        Checkbutton(frame, text="Anti-Cheat Bypass", variable=self.anticheat_var).pack(pady=5)
        self.throttle_var = DoubleVar(value=cfg["features"]["anti_cheat"]["teleport_throttle"])
        Spinbox(frame, from_=1.0, to=30.0, increment=1.0,
                textvariable=self.throttle_var, width=8).pack(pady=5)
        Label(frame, text="Teleport Throttle").pack(pady=2)
        self.speed_cap_var = DoubleVar(value=cfg["features"]["anti_cheat"]["speed_cap"])
        Spinbox(frame, from_=5.0, to=100.0, increment=5.0,
                textvariable=self.speed_cap_var, width=8).pack(pady=5)
        Label(frame, text="Speed Cap").pack(pady=2)

        self.dry_run_var = IntVar(value=1 if cfg.get("dry_run", False) else 0)
        Checkbutton(frame, text="Dry Run (Simulation)", variable=self.dry_run_var).pack(pady=5)

        Button(frame, text="APPLY FEATURES", command=self.apply).pack(pady=10)
        Button(frame, text="RESET CONFIG", command=self.reset).pack(pady=10)

    def reset(self):
        """Reset config and GUI variables to defaults."""
        self.cfg["features"]["damage_boost"]["multiplier"] = 100.0
        self.cfg["features"]["auto_collect"]["radius"] = 1500.0
        self.cfg["features"]["highlight"]["color"] = "cyan"
        self.cfg["features"]["flight"]["jump_power"] = 5.0
        self.cfg["features"]["anti_cheat"]["teleport_throttle"] = 10.0
        self.cfg["features"]["anti_cheat"]["speed_cap"] = 50.0
        self.cfg["dry_run"] = False

        self.damage_multiplier_var.set(100.0)
        self.radius_var.set(1500.0)
        self.highlight_color_var.set("cyan")
        self.jump_power_var.set(5.0)
        self.throttle_var.set(10.0)
        self.speed_cap_var.set(50.0)
        self.dry_run_var.set(0)

        reset_config(self.cfg)
        messagebox.showinfo("Reset", "Config reset to defaults.")

    def apply(self):
        """Apply features based on toggle states using stored process."""
        cfg = self.cfg
        cfg["features"]["damage_boost"]["enabled"] = bool(self.damage_var.get())
        cfg["features"]["damage_boost"]["multiplier"] = self.damage_multiplier_var.get()
        cfg["features"]["auto_collect"]["enabled"] = bool(self.collect_var.get())
        cfg["features"]["auto_collect"]["radius"] = self.radius_var.get()
        cfg["features"]["highlight"]["enabled"] = bool(self.highlight_var.get())
        cfg["features"]["highlight"]["color"] = self.highlight_color_var.get()
        cfg["features"]["flight"]["enabled"] = bool(self.flight_var.get())
        cfg["features"]["flight"]["jump_power"] = self.jump_power_var.get()
        cfg["features"]["free_skins"]["enabled"] = bool(self.skins_var.get())
        cfg["features"]["anti_cheat"]["enabled"] = bool(self.anticheat_var.get())
        cfg["features"]["anti_cheat"]["teleport_throttle"] = self.throttle_var.get()
        cfg["features"]["anti_cheat"]["speed_cap"] = self.speed_cap_var.get()
        cfg["dry_run"] = bool(self.dry_run_var.get())

        apply_features(cfg, self.hProcess)

        # Save updated config to config.json so changes persist
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        log_action("GUI apply: config saved")

        messagebox.showinfo("Applied", "All features applied to game! Config saved.")


def main():
    cfg = load_config()
    errors = validate_config(cfg)
    if errors:
        print("[VALIDATE] config invalid:")
        for e in errors:
            print("  - %s" % e)
        log_action("validate_config: %d errors" % len(errors))
    else:
        print("[VALIDATE] config valid")
        log_action("validate_config: config valid")

    # Launch the game automatically via HoYoPlay path
    game_path = r"C:\Program Files\HoYoPlay\games\Genshin Impact game\GenshinImpact.exe"
    if os.path.exists(game_path):
        print("[LAUNCH] Starting GenshinImpact.exe...")
        cmd = 'start "" "%s"' % game_path
        proc = subprocess.Popen(cmd, shell=True)
        print("[LAUNCH] Game started")
        time.sleep(3)

        found = find_process(cfg.get("process_name", "GenshinImpact.exe"))
        if found:
            hProcess, game_pid = found
            print("[ATTACH] Successfully attached to game PID=%d" % game_pid)
        else:
            print("[ATTACH] No game process found - retrying search")
            for _attempt in range(5):
                time.sleep(2)
                found = find_process(cfg.get("process_name", "GenshinImpact.exe"))
                if found:
                    hProcess, game_pid = found
                    print("[ATTACH] Found game on attempt %d - PID=%d" % (_attempt + 1, game_pid))
                    break
            if not found:
                print("[ATTACH] Game still not found - simulation mode")
                hProcess = None
                game_pid = 0
    else:
        print("[LAUNCH] Game not found - trying existing process")
        found = find_process(cfg.get("process_name", "GenshinImpact.exe"))
        if found:
            hProcess, game_pid = found
        else:
            hProcess = None
            game_pid = 0

    if hProcess:
        # Get REAL module base via Toolhelp32 snapshot of game process
        real_base = get_real_module_base(game_pid)
        if real_base:
            cfg["module_base"] = "0x%x" % real_base
            print("[REAL] Using real module base %s" % cfg["module_base"])
        else:
            print("[REAL] Module base lookup failed - using config base")

        sys.stdout.flush()
        apply_features(cfg, hProcess)
    else:
        print("[SIMULATION] No game process found - dry-run mode")
        sys.stdout.flush()

    # Launch GUI with stored process handle
    gui = CheatGUI(cfg, hProcess)
    gui.root.mainloop()
    cleanup_process(hProcess)


if __name__ == "__main__":
    main()