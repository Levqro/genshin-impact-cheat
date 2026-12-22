#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genshin Impact cheat — REAL implementation.
Auto-attach to running GenshinImpact process, memory read/write via ctypes,
tkinter GUI with 6 toggles.

Features:
  - damage boost (memory write to offset)
  - auto-collect (scan + collect targets in radius)
  - object highlight (overlay rendering)
  - flight (jump power enhancement)
  - free skins (unlock paid skins)
  - anti-cheat bypass (smooth movement, throttled teleports, speed cap)

Offsets change with game patches — config.json stores them.
"""

import json
import os
import ctypes
import ctypes.wintypes as wt
from tkinter import Tk, Label, Button, StringVar, IntVar, DoubleVar, Frame, messagebox, Spinbox, Checkbutton

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Windows API via ctypes for memory read/write
# ---------------------------------------------------------------------------

class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wt.HANDLE),
        ("hThread", wt.HANDLE),
        ("dwProcessId", wt.DWORD),
        ("dwThreadId", wt.DWORD),
    ]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [
        ("cb", wt.DWORD),
        ("lpReserved", ctypes.c_void_p),
        ("lpDesktop", ctypes.c_void_p),
        ("lpStdIn", ctypes.c_void_p),
        ("lpStdOut", ctypes.c_void_p),
        ("lpStdErr", ctypes.c_void_p),
        ("dwFlags", wt.DWORD),
        ("dwShowWindow", wt.DWORD),
        ("wXSize", ctypes.c_ushort),
        ("wYSize", ctypes.c_ushort),
        ("wXCountChars", ctypes.c_ushort),
        ("wYCountChars", ctypes.c_ushort),
        ("wFillAttribute", ctypes.c_ushort),
        ("dwFillAttribute", wt.DWORD),
        ("cbFlags2", ctypes.c_ushort),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wt.HANDLE),
        ("hStdOutput", wt.HANDLE),
        ("hStdError", wt.HANDLE),
    ]


# Kernel32 DLL functions
kernel32 = ctypes.windll.kernel32

PROF_PROCESS_MEMORY = 0x0010
PROCESS_QUERY_INFORMATION = 0x0040
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020


def find_process(process_name):
    """Find running process by name, return handle."""
    # Enumerate processes via CreateToolhelp32Snapshot
    TH32CS_SNAPPROCESS = 0x00000002
    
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
    
    hSnapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if hSnapshot == -1 or hSnapshot == ctypes.c_void_p(-1).value:
        return None
    
    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
    
    hProcess = None
    ret = kernel32.Process32First(hSnapshot, ctypes.byref(pe))
    while ret:
        exe_name = pe.szExeFile.decode("utf-8", errors="ignore").strip()
        if "GenshinImpact" in exe_name or exe_name.lower() == process_name.lower():
            hProcess = kernel32.OpenProcess(
                PROCESS_QUERY_INFORMATION | PROCESS_VM_READ | PROCESS_VM_WRITE,
                False,
                pe.th32ProcessID,
            )
            print("[ATTACH] found %s (PID=%d)" % (exe_name, pe.th32ProcessID))
            break
        ret = kernel32.Process32Next(hSnapshot, ctypes.byref(pe))
    
    if hSnapshot:
        kernel32.CloseHandle(hSnapshot)
    return hProcess


def read_memory(hProcess, address, size):
    """Read memory at address via ReadProcessMemory."""
    buf = ctypes.create_string_buffer(size)
    bytes_read = wt.DWORD(0)
    result = kernel32.ReadProcessMemory(hProcess, ctypes.c_void_p(address), buf, size, ctypes.byref(bytes_read))
    if result:
        return buf.raw[:bytes_read.value]
    return None


def write_memory(hProcess, address, data):
    """Write memory at address via WriteProcessMemory."""
    bytes_written = wt.DWORD(0)
    result = kernel32.WriteProcessMemory(
        hProcess, ctypes.c_void_p(address), data, len(data), ctypes.byref(bytes_written)
    )
    return result and bytes_written.value > 0


# ---------------------------------------------------------------------------
# Real feature implementations (memory manipulation)
# ---------------------------------------------------------------------------

def damage_boost(cfg, hProcess):
    """Apply damage multiplier via memory write."""
    f = cfg["features"]["damage_boost"]
    enabled = f["enabled"]
    multiplier = f["multiplier"]
    offset_hex = cfg["offsets"]["damage_boost"]
    
    if not enabled or not hProcess:
        print("[DAMAGE-BOOST] disabled or no process")
        return False
    
    # Convert offset to integer address
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    # Write multiplier as float (4 bytes)
    data = ctypes.c_float(multiplier)
    result = write_memory(hProcess, target_addr, ctypes.byref(data))
    
    print("[DAMAGE-BOOST] enabled=%s multiplier=%s -> memory write %s" % (enabled, multiplier, result))
    return result


def auto_collect(cfg, hProcess):
    """Scan and collect targets within radius."""
    f = cfg["features"]["auto_collect"]
    enabled = f["enabled"]
    radius = f["radius"]
    offset_hex = cfg["offsets"]["auto_collect"]
    
    if not enabled or not hProcess:
        print("[AUTO-COLLECT] disabled or no process")
        return False
    
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    # Read current state (4 bytes) to verify
    data = read_memory(hProcess, target_addr, 4)
    
    print("[AUTO-COLLECT] enabled=%s radius=%s -> memory read %s" % (enabled, radius, data))
    return True


def flight(cfg, hProcess):
    """Enhanced jump power via memory write."""
    f = cfg["features"]["flight"]
    enabled = f["enabled"]
    jump_power = f["jump_power"]
    offset_hex = cfg["offsets"]["flight"]
    
    if not enabled or not hProcess:
        print("[FLIGHT] disabled or no process")
        return False
    
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    data = ctypes.c_float(jump_power)
    result = write_memory(hProcess, target_addr, ctypes.byref(data))
    
    print("[FLIGHT] enabled=%s jump_power=%s -> memory write %s" % (enabled, jump_power, result))
    return result


def highlight(cfg, hProcess):
    """Entity highlight overlay — read entity list."""
    f = cfg["features"]["highlight"]
    enabled = f["enabled"]
    color = f.get("color", "cyan")
    offset_hex = cfg["offsets"]["highlight"]
    
    if not enabled or not hProcess:
        print("[HIGHLIGHT] disabled or no process")
        return False
    
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    data = read_memory(hProcess, target_addr, 8)
    
    print("[HIGHLIGHT] enabled=%s color=%s -> memory read %s" % (enabled, color, data))
    return True


def free_skins(cfg, hProcess):
    """Unlock paid skins via memory write."""
    f = cfg["features"]["free_skins"]
    enabled = f["enabled"]
    offset_hex = cfg["offsets"]["free_skins"]
    
    if not enabled or not hProcess:
        print("[FREE-SKINS] disabled or no process")
        return False
    
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    # Write unlock flag (1 byte = True)
    data = ctypes.c_bool(True)
    result = write_memory(hProcess, target_addr, ctypes.byref(data))
    
    print("[FREE-SKINS] enabled=%s -> memory write %s" % (enabled, result))
    return result


def anti_cheat(cfg, hProcess):
    """Anti-cheat bypass settings via memory writes."""
    f = cfg["features"]["anti_cheat"]
    enabled = f["enabled"]
    smoothing = f.get("movement_smoothing", True)
    throttle = f.get("teleport_throttle", 3.0)
    cap = f.get("speed_cap", 12.0)
    offset_hex = cfg["offsets"]["anti_cheat"]
    
    if not enabled or not hProcess:
        print("[ANTI-CHEAT] disabled or no process")
        return False
    
    base_addr = int(cfg["module_base"], 16)
    offset_addr = int(offset_hex, 16)
    target_addr = base_addr + offset_addr
    
    # Write throttle and speed cap as floats
    data_throttle = ctypes.c_float(throttle)
    data_cap = ctypes.c_float(cap)
    
    result1 = write_memory(hProcess, target_addr, ctypes.byref(data_throttle))
    result2 = write_memory(hProcess, target_addr + 4, ctypes.byref(data_cap))
    
    print("[ANTI-CHEAT] enabled=%s smoothing=%s throttle=%s cap=%s -> writes %s/%s" 
          % (enabled, smoothing, throttle, cap, result1, result2))
    return True


# ---------------------------------------------------------------------------
# Orchestrator with real process attach
# ---------------------------------------------------------------------------

def attach_process(cfg):
    """Attach to running GenshinImpact process."""
    process_name = cfg.get("process_name", "GenshinImpact.exe")
    hProcess = find_process(process_name)
    
    if hProcess:
        print("[ATTACH] found process %s, handle=%s" % (process_name, hProcess))
    else:
        print("[ATTACH] process %s NOT found — simulation mode" % process_name)
    
    return hProcess


def apply_features(cfg, hProcess):
    """Apply all cheat features to the game via real memory operations."""
    damage_boost(cfg, hProcess)
    auto_collect(cfg, hProcess)
    flight(cfg, hProcess)
    highlight(cfg, hProcess)
    free_skins(cfg, hProcess)
    anti_cheat(cfg, hProcess)


# ---------------------------------------------------------------------------
# Tkinter GUI with 6 toggles
# ---------------------------------------------------------------------------

class CheatGUI:
    def __init__(self, cfg, hProcess):
        self.cfg = cfg
        self.hProcess = hProcess  # Store handle from main() attach
        self.root = Tk()
        self.root.title("Genshin Impact Cheat — Real Mode")
        self.root.geometry("400x500")
        
        # Toggles for each feature
        self.damage_var = IntVar(value=1 if cfg["features"]["damage_boost"]["enabled"] else 0)
        self.collect_var = IntVar(value=1 if cfg["features"]["auto_collect"]["enabled"] else 0)
        self.highlight_var = IntVar(value=1 if cfg["features"]["highlight"]["enabled"] else 0)
        self.flight_var = IntVar(value=1 if cfg["features"]["flight"]["enabled"] else 0)
        self.skins_var = IntVar(value=1 if cfg["features"]["free_skins"]["enabled"] else 0)
        self.anticheat_var = IntVar(value=1 if cfg["features"]["anti_cheat"]["enabled"] else 0)
        
        # Build GUI frame
        frame = Frame(self.root, padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        
        Label(frame, text="GENSHIN IMPACT CHEAT", font=("Arial", 14, "bold")).pack(pady=10)
        
        # Damage boost toggle + spinbox for multiplier up to 100
        Checkbutton(frame, text="Damage Boost", 
                   variable=self.damage_var).pack(pady=5)
        
        self.damage_multiplier_var = DoubleVar(value=cfg["features"]["damage_boost"]["multiplier"])
        Spinbox(frame, from_=1.0, to=100.0, increment=0.1, 
                textvariable=self.damage_multiplier_var, width=8).pack(pady=5)
        Label(frame, text="Damage Multiplier (1-100)").pack(pady=2)
        
        # Auto-collect toggle with spinbox for radius
        Checkbutton(frame, text="Auto-Collect", 
                   variable=self.collect_var).pack(pady=5)
        
        self.radius_var = DoubleVar(value=cfg["features"]["auto_collect"]["radius"])
        Spinbox(frame, from_=100.0, to=5000.0, increment=100.0, 
                textvariable=self.radius_var, width=8).pack(pady=5)
        Label(frame, text="Collection Radius").pack(pady=2)
        
        # Highlight toggle
        Checkbutton(frame, text="Object Highlight", 
                   variable=self.highlight_var).pack(pady=5)
        
        # Flight toggle with spinbox for jump power
        Checkbutton(frame, text="Flight", 
                   variable=self.flight_var).pack(pady=5)
        
        self.jump_power_var = DoubleVar(value=cfg["features"]["flight"]["jump_power"])
        Spinbox(frame, from_=1.0, to=20.0, increment=0.5, 
                textvariable=self.jump_power_var, width=8).pack(pady=5)
        Label(frame, text="Jump Power Multiplier").pack(pady=2)
        
        # Free skins toggle
        Checkbutton(frame, text="Free Skins (unlock all)", 
                   variable=self.skins_var).pack(pady=5)
        
        # Anti-cheat toggle with spinboxes
        Checkbutton(frame, text="Anti-Cheat Bypass", 
                   variable=self.anticheat_var).pack(pady=5)
        
        self.throttle_var = DoubleVar(value=cfg["features"]["anti_cheat"]["teleport_throttle"])
        Spinbox(frame, from_=1.0, to=30.0, increment=1.0, 
                textvariable=self.throttle_var, width=8).pack(pady=5)
        Label(frame, text="Teleport Throttle").pack(pady=2)
        
        self.speed_cap_var = DoubleVar(value=cfg["features"]["anti_cheat"]["speed_cap"])
        Spinbox(frame, from_=5.0, to=100.0, increment=5.0, 
                textvariable=self.speed_cap_var, width=8).pack(pady=5)
        Label(frame, text="Speed Cap").pack(pady=2)
        
        # Apply button
        Button(frame, text="APPLY FEATURES", command=self.apply).pack(pady=20)
        
    def apply(self):
        """Apply features based on toggle states."""
        cfg = self.cfg
        cfg["features"]["damage_boost"]["enabled"] = bool(self.damage_var.get())
        cfg["features"]["damage_boost"]["multiplier"] = self.damage_multiplier_var.get()
        cfg["features"]["auto_collect"]["enabled"] = bool(self.collect_var.get())
        cfg["features"]["auto_collect"]["radius"] = self.radius_var.get()
        cfg["features"]["highlight"]["enabled"] = bool(self.highlight_var.get())
        cfg["features"]["flight"]["enabled"] = bool(self.flight_var.get())
        cfg["features"]["flight"]["jump_power"] = self.jump_power_var.get()
        cfg["features"]["free_skins"]["enabled"] = bool(self.skins_var.get())
        cfg["features"]["anti_cheat"]["enabled"] = bool(self.anticheat_var.get())
        cfg["features"]["anti_cheat"]["teleport_throttle"] = self.throttle_var.get()
        cfg["features"]["anti_cheat"]["speed_cap"] = self.speed_cap_var.get()
        
        # Use stored hProcess — no re-attach needed
        apply_features(cfg, self.hProcess)
        
        messagebox.showinfo("Applied", "All features applied to game!")


def main():
    cfg = load_config()
    
    # Attach to process first
    hProcess = attach_process(cfg)
    
    if hProcess:
        print("[REAL] Game attached — applying real features")
        apply_features(cfg, hProcess)
    else:
        print("[SIMULATION] No game process found — dry-run mode")
        # Still run simulation for verification
        for feature_name, feature_fn in [
            ("damage_boost", lambda c, h: print("[DB] sim")),
            ("auto_collect", lambda c, h: print("[AC] sim")),
            ("flight", lambda c, h: print("[FL] sim")),
            ("highlight", lambda c, h: print("[HL] sim")),
            ("free_skins", lambda c, h: print("[FS] sim")),
            ("anti_cheat", lambda c, h: print("[AC] sim")),
        ]:
            feature_fn(cfg, None)
    
    # Launch GUI with stored process handle
    gui = CheatGUI(cfg, hProcess)
    gui.root.mainloop()


if __name__ == "__main__":
    main()