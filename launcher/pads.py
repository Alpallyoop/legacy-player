"""Physical controller profiles ("pads").

Two layers keep this simple for any controller:
  1. A pad profile maps what *this* physical pad sends (raw button N, or an axis moved a
     direction) to one of 17 standard controls (south face button, shoulder, d-pad...).
  2. A console layout (controllers.py) maps standard controls to a console's buttons.

Browsers already present most pads (Xbox, PlayStation, Switch Pro, 8BitDo...) in the
standard layout, so mapping is only needed for odd pads or to rebind a button.
"""
from __future__ import annotations

import re

from .controllers import STANDARD_NAMES

MAX_PLAYERS = 4
MAX_RAW_INDEX = 63

# RetroPad role for each standard control. Triggers (6, 7) are axes in XInput, so they are
# left to RetroArch's own autoconfig.
RETROPAD_ROLE = {0: "b", 1: "a", 2: "y", 3: "x", 4: "l", 5: "r", 6: "l2", 7: "r2", 8: "select",
                 9: "start", 10: "l3", 11: "r3", 12: "up", 13: "down", 14: "left", 15: "right"}
# Standard button index -> bit in XInput's wButtons mask (XINPUT_GAMEPAD_*). Used for Dolphin's XInput names.
XINPUT_BIT = {0: 12, 1: 13, 2: 14, 3: 15, 4: 8, 5: 9, 8: 5, 9: 4, 10: 6, 11: 7, 12: 0, 13: 1, 14: 2, 15: 3}
# Standard button index -> the button number RetroArch's xinput joypad driver uses. That driver numbers buttons by
# its button_index_to_bitmap_code table: A, B, X, Y, LB, RB, START, BACK, L3, R3, GUIDE (input/drivers_joypad/
# xinput_joypad.c), and reads the d-pad as hat 0 ("h0up"...). Its own XInput autoconfig uses the same numbers.
RETROARCH_XINPUT_BUTTON = {0: "0", 1: "1", 2: "2", 3: "3", 4: "4", 5: "5", 9: "6", 8: "7", 10: "8", 11: "9", 16: "10",
                           12: "h0up", 13: "h0down", 14: "h0left", 15: "h0right"}
MAX_DEVICE_INDEX = 15


def pad_key(pad_id: str) -> str:
    key = re.sub(r"\s+", " ", str(pad_id)).strip().lower()
    if not key or len(key) > 160:
        raise ValueError("unknown controller id")
    return key


def parse_vendor_product(pad_id: str) -> tuple[str | None, str | None]:
    match = re.search(r"vendor:\s*([0-9a-f]{4})\s+product:\s*([0-9a-f]{4})", pad_id, re.I) \
        or re.match(r"([0-9a-f]{4})-([0-9a-f]{4})-", pad_id, re.I)
    return (match.group(1).lower(), match.group(2).lower()) if match else (None, None)


def _binding(raw) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("a binding must be an object")
    index = raw.get("i")
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= MAX_RAW_INDEX:
        raise ValueError("binding index must be a whole number")
    if raw.get("t") == "b":
        return {"t": "b", "i": index}
    if raw.get("t") == "a" and raw.get("d") in (-1, 1):
        return {"t": "a", "i": index, "d": raw["d"]}
    # a hat switch reported as one axis (many DirectInput pads' D-pads): d is its position, 0 up, 2 right, 4 down, 6 left
    position = raw.get("d")
    if raw.get("t") == "h" and isinstance(position, int) and not isinstance(position, bool) and 0 <= position <= 7:
        return {"t": "h", "i": index, "d": position}
    raise ValueError("a binding must be a button, an axis direction or a hat position")


def validate_profile(pad_id: str, body: dict) -> dict:
    key = pad_key(pad_id)
    bindings = {}
    for slot, raw in (body.get("bindings") or {}).items():
        if not str(slot).isdigit() or int(slot) not in STANDARD_NAMES:
            raise ValueError(f"unknown standard control: {slot}")
        bindings[str(int(slot))] = _binding(raw)
    if len({(b["t"], b["i"], b.get("d")) for b in bindings.values()}) != len(bindings):
        raise ValueError("two controls use the same physical input")
    name = str(body.get("name") or "Controller").strip()[:80] or "Controller"
    vendor, product = parse_vendor_product(str(pad_id))
    profile = {"key": key, "name": name, "standard": bool(body.get("standard")),
               "vendor": vendor, "product": product, "bindings": bindings}
    index = body.get("index")
    if index is not None:
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= MAX_DEVICE_INDEX:
            raise ValueError("controller index must be a whole number from 0 to 15")
        profile["index"] = index
    return profile


def with_device_index(profile: dict, index) -> dict:
    """A copy of the profile that remembers which connected controller it is (the slot the browser/XInput reports),
    or the profile unchanged when the index is not a sensible number."""
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= MAX_DEVICE_INDEX:
        return profile
    return {**profile, "index": index}


def device_index(profile: dict | None, player: int) -> int:
    """Which connected controller drives this player: the index stored with the assigned pad, or (for profiles saved
    before the index was recorded) the player's own position."""
    index = (profile or {}).get("index")
    if isinstance(index, int) and not isinstance(index, bool) and 0 <= index <= MAX_DEVICE_INDEX:
        return index
    return player - 1


def translate(profile: dict | None, slot: int) -> dict | None:
    """The physical input that triggers a standard control for this pad."""
    if profile and str(slot) in profile["bindings"]:
        return profile["bindings"][str(slot)]
    if profile and any(b["t"] == "b" and b["i"] == slot for b in profile["bindings"].values()):
        return None  # that physical button was given to another control
    return {"t": "b", "i": slot}


# The analog sticks and triggers as RetroArch's xinput driver numbers them (the same numbers its own XInput autoconfig
# uses): left stick axes 0/1, right stick 2/3, triggers 4/5. Y is reversed: RetroArch's "plus" is down.
RETROARCH_XINPUT_ANALOG = {"l_x_plus": "+0", "l_x_minus": "-0", "l_y_plus": "-1", "l_y_minus": "+1",
                           "r_x_plus": "+2", "r_x_minus": "-2", "r_y_plus": "-3", "r_y_minus": "+3"}
# Consoles with no analog stick: there the left stick may move the d-pad ("auto"). Everywhere else the stick stays a stick,
# so moving it never also presses the d-pad.
NO_STICK_CONSOLES = frozenset({"nes", "snes", "gb", "gbc", "gba", "genesis", "megadrive", "sms", "gg", "pce", "tg16",
                               "neogeo", "ngp", "ngpc", "ws", "wsc", "atari2600", "atari7800", "lynx", "32x", "segacd",
                               "virtualboy", "msx", "c64", "arcade", "mame", "fbneo"})
STICK_DPAD_MODES = ("auto", "never", "always")


def stick_dpad_mode(choice: str, console_id: str) -> str:
    """RetroArch's analog_dpad_mode for this console: "1" lets the left stick move the d-pad, "0" keeps them apart."""
    if choice == "always":
        return "1"
    if choice == "never":
        return "0"
    return "1" if str(console_id).lower() in NO_STICK_CONSOLES else "0"


def _ra_input(binding: dict) -> tuple[str, str] | None:
    """(kind, value) for a raw pad input as RetroArch reads it: ("btn", "3"), ("btn", "h0up") or ("axis", "+2").
    For pads that are not in the standard layout the browser numbers buttons, axes and the hat in DirectInput's own
    order (buttons 0.., axes X Y Z Rx Ry Rz, the hat last), which is the order RetroArch's DirectInput side uses."""
    if binding["t"] == "b":
        return ("btn", str(binding["i"]))
    if binding["t"] == "a":
        return ("axis", ("+" if binding["d"] > 0 else "-") + str(binding["i"]))
    if binding["t"] == "h":
        direction = {0: "up", 2: "right", 4: "down", 6: "left"}.get(binding["d"])
        return ("btn", "h0" + direction) if direction else None
    return None


def retroarch_pad_config(profile: dict, player: int, console_id: str = "", stick_dpad: str = "auto") -> tuple[list[str], list[str]]:
    """RetroArch config lines for one player's pad. Returns (lines, notes).

    Every digital control gets exactly one input and its other kind is cleared ("nul"), so a stick that once was bound to
    the d-pad or a face button in RetroArch's own settings no longer presses it. The sticks and triggers are written
    as analog inputs, and whether the left stick also moves the d-pad follows stick_dpad (see stick_dpad_mode)."""
    lines, notes = [], []
    standard = bool(profile.get("standard"))
    if not standard and not profile.get("bindings"):
        return lines, ["This pad is not in the standard layout and has not been mapped yet, so RetroArch's own auto-detection is left in charge. Map its buttons once on the Controllers page."]
    p = f"input_player{player}_"
    lines.append(f'{p}joypad_index = "{device_index(profile, player)}"')
    lines.append(f'{p}analog_dpad_mode = "{stick_dpad_mode(stick_dpad, console_id)}"')
    for slot, role in RETROPAD_ROLE.items():
        binding = translate(profile, slot)
        if standard and slot in (6, 7) and (binding is None or (binding["t"] == "b" and binding["i"] == slot)):
            # XInput triggers are analog axes 4 and 5
            lines += [f'{p}{role}_btn = "nul"', f'{p}{role}_axis = "+{slot - 2}"']
            continue
        if binding is None:
            lines += [f'{p}{role}_btn = "nul"', f'{p}{role}_axis = "nul"']
            continue
        if standard:
            if binding["t"] == "b" and binding["i"] in RETROARCH_XINPUT_BUTTON:
                ra = ("btn", RETROARCH_XINPUT_BUTTON[binding["i"]])
            elif binding["t"] == "b" and binding["i"] in (6, 7):
                ra = ("axis", f'+{binding["i"] - 2}')
            else:
                ra = None
        else:
            ra = _ra_input(binding)
        if ra is None:
            notes.append(f"{STANDARD_NAMES[slot]} uses an input RetroArch reads differently, so RetroArch's own setting is kept.")
            continue
        kind, value = ra
        other = "axis" if kind == "btn" else "btn"
        lines += [f'{p}{role}_{kind} = "{value}"', f'{p}{role}_{other} = "nul"']
    if standard:
        lines += [f'{p}{name}_axis = "{value}"' for name, value in RETROARCH_XINPUT_ANALOG.items()]
    return lines, notes
