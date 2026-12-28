# PinchZoom: pinch on the trackpad to zoom the timeline and the node editors in DaVinci Resolve.
# Workspace > Scripts > PinchZoom opens the settings window.
# The pinch itself runs in the background and stops when Resolve quits.
# SPDX-License-Identifier: MIT

DEFAULTS = {
    "enabled": True,        # main switch
    "timeline": True,       # Edit page and every page not listed below
    "fusion": True,         # Fusion node editor
    "color": True,          # Color node editor
    "speed": 500,           # 100 to 1500
    "invert": False,        # reverse the zoom direction
    "autostart": True,      # start together with Resolve
}

OPTION, COMMAND = 0x80000, 0x100000

# Where the pinch works on each page:
# left, top, right, bottom as a fraction (0 to 1) of the Resolve window.
LOWER_HALF = (0.0, 0.5, 1.0, 1.0)
AREAS = {
    "timeline": LOWER_HALF,
    "fusion": LOWER_HALF,
    "color": (0.445, 0.06, 0.755, 0.345),
}

HELP = {
    "enabled": "Turns PinchZoom on or off. When off, the trackpad behaves as it normally does.",
    "timeline": "Pinch over the lower half of the window to zoom the timeline. "
                "To zoom at the pointer instead of the playhead, turn on View > Zoom Around Mouse Pointer.",
    "fusion": "Pinch over the lower half of the Fusion page to zoom the node editor.",
    "color": "Pinch over the node editor at the top of the Color page to zoom it.",
    "speed": "How much a pinch zooms. Move right for faster, left for finer control.",
    "invert": "Swaps the directions: spreading your fingers zooms out instead of in.",
    "autostart": "Starts PinchZoom each time DaVinci Resolve opens. "
                 "When off, open this window once to start it.",
}

import ctypes as C
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
SETTINGS = HOME + "/Library/Application Support/PinchZoom/settings.json"
LOCK = HOME + "/Library/Caches/pinchzoom-resolve.lock"
WINDOW_LOG = HOME + "/Library/Caches/pinchzoom-window.log"
WINDOW_LOCK = HOME + "/Library/Caches/pinchzoom-window.lock"
LOGO = HOME + "/Library/Application Support/PinchZoom/logo.png"
PRIVACY_PAGE = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
LOG = HOME + "/Library/Caches/pinchzoom.log"
SCRIPT = HOME + ("/Library/Application Support/Blackmagic Design/DaVinci Resolve"
                 "/Fusion/Scripts/Utility/PinchZoom.py")
PYTHON = ("/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Resources"
          "/ResolvePython/ResolvePython")
API = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"


def load_settings():
    settings = dict(DEFAULTS)
    try:
        with open(SETTINGS) as f:
            saved = json.load(f)
        settings.update({k: v for k, v in saved.items() if type(v) is type(DEFAULTS.get(k))})
    except (OSError, ValueError, AttributeError):
        pass  # missing or damaged file: use the defaults
    return settings


def save_settings(settings):
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS + ".tmp", "w") as f:
        json.dump(settings, f, indent=2)
    os.replace(SETTINGS + ".tmp", SETTINGS)


def resolve_api():
    if API not in sys.path:
        sys.path.append(API)
    import DaVinciResolveScript
    return DaVinciResolveScript


def lock_file(path):
    """Return the locked file, or None when another process holds the lock."""
    f = open(path, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


CG = C.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
CF = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
P = C.c_void_p


class Point(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double)]


class Rect(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double), ("w", C.c_double), ("h", C.c_double)]


def bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, list(args)
    return f


CALLBACK = C.CFUNCTYPE(P, P, C.c_uint32, P, P)
tap_create = bind(CG, "CGEventTapCreate", P, C.c_uint32, C.c_uint32, C.c_uint32, C.c_uint64, CALLBACK, P)
tap_enable = bind(CG, "CGEventTapEnable", None, P, C.c_bool)
get_int = bind(CG, "CGEventGetIntegerValueField", C.c_int64, P, C.c_uint32)
get_double = bind(CG, "CGEventGetDoubleValueField", C.c_double, P, C.c_uint32)
set_int = bind(CG, "CGEventSetIntegerValueField", None, P, C.c_uint32, C.c_int64)
get_location = bind(CG, "CGEventGetLocation", Point, P)
set_flags = bind(CG, "CGEventSetFlags", None, P, C.c_uint64)
post = bind(CG, "CGEventPost", None, C.c_uint32, P)
new_scroll = bind(CG, "CGEventCreateScrollWheelEvent2", P, P, C.c_uint32, C.c_uint32, C.c_int32, C.c_int32, C.c_int32)
new_key = bind(CG, "CGEventCreateKeyboardEvent", P, P, C.c_uint16, C.c_bool)
keys_down = bind(CG, "CGEventSourceFlagsState", C.c_uint64, C.c_int32)
window_list = bind(CG, "CGWindowListCopyWindowInfo", P, C.c_uint32, C.c_uint32)
rect_from_dict = bind(CG, "CGRectMakeWithDictionaryRepresentation", C.c_bool, P, C.POINTER(Rect))
ax_trusted = bind(CG, "AXIsProcessTrustedWithOptions", C.c_bool, P)

release = bind(CF, "CFRelease", None, P)
array_count = bind(CF, "CFArrayGetCount", C.c_long, P)
array_get = bind(CF, "CFArrayGetValueAtIndex", P, P, C.c_long)
dict_get = bind(CF, "CFDictionaryGetValue", P, P, P)
dict_new = bind(CF, "CFDictionaryCreate", P, P, C.POINTER(P), C.POINTER(P), C.c_long, P, P)
number_get = bind(CF, "CFNumberGetValue", C.c_bool, P, C.c_long, P)
port_source = bind(CF, "CFMachPortCreateRunLoopSource", P, P, P, C.c_long)
loop_current = bind(CF, "CFRunLoopGetCurrent", P)
loop_add = bind(CF, "CFRunLoopAddSource", None, P, P, P)
loop_run = bind(CF, "CFRunLoopRunInMode", C.c_int32, P, C.c_double, C.c_bool)


def const(lib, name):
    return P.in_dll(lib, name)


OWNER_PID = const(CG, "kCGWindowOwnerPID")
LAYER = const(CG, "kCGWindowLayer")
BOUNDS = const(CG, "kCGWindowBounds")
DEFAULT_MODE = const(CF, "kCFRunLoopDefaultMode")

SESSION_TAP = 1
GESTURE = 29                              # trackpad gesture events
GESTURE_KIND, ZOOM, AMOUNT = 110, 8, 113  # undocumented by Apple
GESTURE_PHASE = 132                       # phase of the pinch, also undocumented
SCROLL_PHASE = 99                         # kCGScrollWheelEventScrollPhase
BEGAN, CHANGED, ENDED, CANCELLED, MAY_BEGIN = 1, 2, 4, 8, 128
OPTION_KEYCODE = 58
TAP_DISABLED = (0xFFFFFFFE, 0xFFFFFFFF)

state = {"tap": None, "resolve": 0, "last": 0.0, "key": None, "rest": 0.0, "api": None, "scrolling": False, "option": False, "settings": dict(DEFAULTS)}


def number(info, key):
    value, ref = C.c_int64(-1), dict_get(info, key)
    if ref:
        number_get(ref, 4, C.byref(value))  # 4 = SInt64
    return value.value


def current_page():
    """The page open in Resolve: edit, fusion, color..."""
    try:
        if state["api"] is None:
            state["api"] = resolve_api().scriptapp("Resolve")
        return state["api"].GetCurrentPage()
    except Exception:
        state["api"] = None  # try again on the next pinch
        return None


def resolve_window_at(x, y):
    """The Resolve window under the pointer, or None when something else is there."""
    windows = window_list(1 | 16, 0)  # on-screen windows only, without the desktop
    if not windows:
        return None
    try:
        for i in range(array_count(windows)):
            info, r = array_get(windows, i), Rect()
            if number(info, LAYER) != 0 or not rect_from_dict(dict_get(info, BOUNDS), C.byref(r)):
                continue
            if r.x <= x < r.x + r.w and r.y <= y < r.y + r.h:
                # The first window under the pointer is the visible one.
                return r if number(info, OWNER_PID) == state["resolve"] else None
        return None
    finally:
        release(windows)


def key_for(x, y):
    """The key to send with the scroll here, or None to leave the pinch alone."""
    r = resolve_window_at(x, y)
    if r is None:
        return None
    page = current_page()
    area = page if page in ("fusion", "color") else "timeline"
    if not state["settings"][area]:
        return None
    key = COMMAND if area == "fusion" else OPTION
    left, top, right, bottom = AREAS[area]
    across, down = (x - r.x) / r.w, (y - r.y) / r.h
    return key if left <= across <= right and top <= down <= bottom else None


def send_scroll(amount, key, phase):
    event = new_scroll(None, 0, 1, amount, 0, 0)  # 0 = pixels
    if event:
        set_flags(event, key)
        set_int(event, SCROLL_PHASE, phase)
        post(SESSION_TAP, event)
        release(event)


def press_option(down):
    event = new_key(None, OPTION_KEYCODE, down)
    if event:
        set_flags(event, OPTION if down else 0)
        post(SESSION_TAP, event)
        release(event)
        state["option"] = down


def begin_scroll():
    """Do it like a hand would: press Option, touch the trackpad, then scroll.

    Without the real Option press, Resolve zooms around the playhead instead of the pointer.
    """
    state["scrolling"] = True
    if state["key"] == OPTION and not keys_down(0) & OPTION:
        press_option(True)
    send_scroll(0, state["key"], MAY_BEGIN)


def end_scroll():
    """Finish the scroll, as the trackpad does when the fingers lift."""
    if state["scrolling"]:
        state["scrolling"] = False
        send_scroll(0, state["key"], ENDED)
    if state["option"]:
        press_option(False)


def handle(kind, event):
    """Return True when the pinch was converted and the original must be swallowed."""
    if kind in TAP_DISABLED:
        tap_enable(state["tap"], True)
        return False
    if kind != GESTURE or get_int(event, GESTURE_KIND) != ZOOM:
        return False

    # Decided once, at the start of each pinch.
    now = time.monotonic()
    if now - state["last"] > 0.3:
        end_scroll()  # in case the previous pinch never reported its end
        point = get_location(event)
        state["settings"] = load_settings()  # changes apply from the next pinch
        on = state["settings"]["enabled"]
        state["key"], state["rest"] = key_for(point.x, point.y) if on else None, 0.0
    state["last"] = now
    finished = get_int(event, GESTURE_PHASE) in (ENDED, CANCELLED)
    if finished:
        state["last"] = 0.0  # the next pinch starts fresh
    if state["key"] is None:
        return False

    state["rest"] += get_double(event, AMOUNT) * state["settings"]["speed"] * (-1 if state["settings"]["invert"] else 1)
    pixels = int(state["rest"])
    if pixels:
        state["rest"] -= pixels
        # Resolve expects a scroll with a beginning, a middle and an end.
        phase = CHANGED
        if not state["scrolling"]:
            begin_scroll()
            phase = BEGAN
        send_scroll(max(-500, min(500, pixels)), state["key"], phase)
    if finished:
        end_scroll()
    return True


@CALLBACK
def on_event(proxy, kind, event, info):
    try:
        return None if handle(kind, event) else event
    except Exception:
        return event  # never block the trackpad


def trusted(prompt):
    keys = (P * 1)(const(CG, "kAXTrustedCheckOptionPrompt").value)
    values = (P * 1)(const(CF, "kCFBooleanTrue" if prompt else "kCFBooleanFalse").value)
    options = dict_new(None, keys, values, 1, None, None)
    try:
        return ax_trusted(options)
    finally:
        release(options)


def notify(text):
    print("PinchZoom: " + text)
    subprocess.Popen(["/usr/bin/osascript", "-e",
                      'display notification "%s" with title "PinchZoom"' % text])


def resolve_alive():
    try:
        os.kill(state["resolve"], 0)
        return True
    except OSError:
        return False


def run_pinch(auto):
    """The background process that turns the pinch into a zoom."""
    if auto and not load_settings()["autostart"]:
        print("PinchZoom: automatic start is off")
        return
    lock = lock_file(LOCK)
    if lock is None:
        print("PinchZoom: already running")
        return
    lock.truncate(0)
    lock.write("%d %s" % (os.getpid(), os.path.getmtime(SCRIPT)))
    lock.flush()

    # -a: Resolve can be a parent of this script, and pgrep hides parents without it.
    found = subprocess.run(["/usr/bin/pgrep", "-a", "-x", "Resolve"], capture_output=True, text=True).stdout.split()
    if not found:
        notify("Could not find DaVinci Resolve")
        return
    state["resolve"] = int(found[0])

    if not trusted(False):
        print("PinchZoom: waiting for permission")
        if auto:
            start("window", WINDOW_LOG)  # shows how to allow it
        while not trusted(False):
            if not resolve_alive():
                return
            time.sleep(2)

    state["tap"] = tap_create(SESSION_TAP, 0, 0, 1 << GESTURE, on_event, None)
    if not state["tap"]:
        notify("Could not start. Restart Resolve and try again")
        return
    loop_add(loop_current(), port_source(None, state["tap"], 0), DEFAULT_MODE)
    print("PinchZoom: running")

    # Option must never stay pressed, not even when the script stops in the middle of a pinch.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        while resolve_alive():
            loop_run(DEFAULT_MODE, 0.25, False)
            if state["scrolling"] and time.monotonic() - state["last"] > 0.5:
                end_scroll()
    finally:
        end_scroll()


def start(mode, log_path):
    """Run this script on its own, with Resolve's Python."""
    with open(log_path, "w") as log:
        subprocess.Popen([PYTHON, "-u", SCRIPT], env={**os.environ, "PINCHZOOM_AUTO": mode},
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


def take_over(path):
    """Stop the process that holds the lock, then return the locked file."""
    with open(path) as f:
        pid = f.read().partition(" ")[0]
    if pid.isdigit():
        os.kill(int(pid), signal.SIGTERM)
    for _ in range(20):
        time.sleep(0.1)
        lock = lock_file(path)
        if lock:
            return lock
    return None


def ensure_running():
    """Start the background process, or restart it when this script was updated."""
    lock = lock_file(LOCK)
    if lock is None:
        with open(LOCK) as f:
            if f.read().partition(" ")[2] == str(os.path.getmtime(SCRIPT)):
                return
        lock = take_over(LOCK)
    if lock:
        lock.close()
    start("0", LOG)


def connect_ui():
    """Resolve's window toolkit. Right after Resolve opens it needs a moment to be ready."""
    api = resolve_api()
    for _ in range(60):
        try:
            ui = api.scriptapp("Resolve").Fusion().UIManager
            if ui:
                return api, ui
        except (AttributeError, TypeError):
            pass
        time.sleep(1)
    sys.exit("PinchZoom: Resolve did not answer")


def header(ui, title, text):
    image = '<td><img src="%s" width="48" height="48"></td>' % LOGO if os.path.exists(LOGO) else ""
    return ui.Label({"Weight": 0, "Text": (
        '<table><tr>%s<td style="padding-left:10px; vertical-align:middle"><b>%s</b><br>%s</td></tr></table>'
        % (image, title, text))})


def show_setup(api, ui):
    """Explain the missing permission and lead to it. Return True once it is granted."""
    def line(text, style=""):
        return ui.Label({"Text": text, "StyleSheet": style, "Weight": 0})

    dispatcher = api.UIDispatcher(ui)
    window = dispatcher.AddWindow(
        {"ID": "PinchZoomWindow", "WindowTitle": "PinchZoom", "Geometry": [500, 250, 390, 330]},
        ui.VGroup({"Spacing": 7}, [
            header(ui, "One permission needed", "PinchZoom cannot read the pinch yet"),
            ui.VGap(4),
            line("1. Click <b>Open System Settings</b>."),
            line("2. Turn on <b>DaVinci Resolve</b> in the list."),
            line("Not there? Click <b>+</b> and choose it from Applications."),
            line("3. Come back here. PinchZoom continues by itself."),
            ui.VGap(4),
            line("The permission belongs to DaVinci Resolve, so it also", "color: #8a8f9c;"),
            line("covers other scripts and plug-ins that Resolve runs.", "color: #8a8f9c;"),
            ui.VGap(0, 1),
            ui.HGroup({"Weight": 0}, [
                ui.Button({"ID": "later", "Text": "Not now"}),
                ui.Button({"ID": "open", "Text": "Open System Settings", "Default": True}),
            ]),
        ]))
    timer = ui.Timer({"ID": "poll", "Interval": 1000})
    granted = []

    def open_settings(event):
        trusted(True)  # adds DaVinci Resolve to the list
        subprocess.Popen(["/usr/bin/open", PRIVACY_PAGE])

    def poll(event):
        if trusted(False):
            granted.append(True)
            dispatcher.ExitLoop()

    def close(event):
        dispatcher.ExitLoop()

    window.On["open"].Clicked = open_settings
    window.On["later"].Clicked = close
    window.On["PinchZoomWindow"].Close = close
    dispatcher.On.Timeout = poll
    window.Show()
    window.Raise()
    window.ActivateWindow()
    timer.Start()
    dispatcher.RunLoop()
    timer.Stop()
    window.Hide()
    return bool(granted)


def show_window():
    api, ui = connect_ui()
    lock = lock_file(WINDOW_LOCK) or take_over(WINDOW_LOCK)  # always show the latest version
    if lock is None:
        return
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    for old in (ui.FindWindows("PinchZoomWindow") or {}).values():
        old.Hide()
    if trusted(False) or show_setup(api, ui):
        show_settings(api, ui)


def show_settings(api, ui):
    settings = load_settings()
    dispatcher = api.UIDispatcher(ui)

    def info(name):
        return ui.Label({"Text": "\u24d8", "ToolTip": HELP[name], "Weight": 0,
                         "StyleSheet": "color: #8a8f9c; font-size: 15px;"})

    def check(name, text):
        box = ui.CheckBox({"ID": name, "Text": text, "Checked": settings[name],
                           "ToolTip": HELP[name], "Weight": 1, "Events": {"Toggled": True}})
        return ui.HGroup({"Weight": 0}, [box, info(name)])

    def title(text):
        return ui.Label({"Text": "<b>%s</b>" % text, "Weight": 0})

    window = dispatcher.AddWindow(
        {"ID": "PinchZoomWindow", "WindowTitle": "PinchZoom", "Geometry": [500, 250, 340, 460]},
        ui.VGroup({"Spacing": 8}, [
            header(ui, "PinchZoom", "Pinch to zoom in DaVinci Resolve"),
            check("enabled", "Enable PinchZoom"),
            ui.VGap(6),
            title("Works in"),
            check("timeline", "Timeline"),
            check("fusion", "Fusion nodes"),
            check("color", "Color nodes"),
            ui.VGap(6),
            title("Zoom"),
            ui.HGroup({"Weight": 0}, [
                ui.Label({"Text": "Speed", "Weight": 1}),
                ui.Label({"ID": "speed_text", "Text": str(settings["speed"]), "Weight": 0}),
                info("speed"),
            ]),
            ui.Slider({"ID": "speed", "Orientation": "Horizontal", "Minimum": 100, "Maximum": 1500,
                       "Value": settings["speed"], "Weight": 0,
                       "ToolTip": HELP["speed"], "Events": {"ValueChanged": True}}),
            check("invert", "Reverse direction"),
            ui.VGap(6),
            check("autostart", "Start with Resolve"),
            ui.VGap(0, 1),
            ui.HGroup({"Weight": 0}, [
                ui.Button({"ID": "reset", "Text": "Reset"}),
                ui.Button({"ID": "close", "Text": "Close"}),
            ]),
        ]))
    items = window.GetItems()
    checks = [name for name in DEFAULTS if type(DEFAULTS[name]) is bool]

    def show(values):
        for name in checks:
            items[name].Checked = values[name]
        items["speed"].Value = values["speed"]
        items["speed_text"].Text = str(values["speed"])

    def changed(event=None):
        for name in checks:
            settings[name] = bool(items[name].Checked)
        settings["speed"] = int(items["speed"].Value)
        items["speed_text"].Text = str(settings["speed"])
        save_settings(settings)

    def reset(event):
        show(DEFAULTS)
        changed()

    def close(event):
        dispatcher.ExitLoop()

    show(settings)
    for name in checks:
        window.On[name].Toggled = changed
    window.On["speed"].ValueChanged = changed
    window.On["reset"].Clicked = reset
    window.On["close"].Clicked = close
    window.On["PinchZoomWindow"].Close = close
    window.Show()
    window.Raise()
    window.ActivateWindow()
    dispatcher.RunLoop()
    window.Hide()


def main():
    # 1 = started with Resolve, 0 = started from the menu, window = settings, unset = menu click
    mode = os.environ.get("PINCHZOOM_AUTO")
    if mode == "window":
        show_window()
    elif mode is not None:
        run_pinch(auto=mode == "1")
    else:
        ensure_running()
        start("window", WINDOW_LOG)


main()
