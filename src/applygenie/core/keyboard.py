import asyncio
import logging
import random
import time
from typing import Union
from pynput.keyboard import Controller, Key, KeyCode

from applygenie.config import BLOCKED_KEY_COMBOS, BLOCKED_KEY_SETS

logger = logging.getLogger(__name__)
keyboard = Controller()

_COMBO_TOKEN_ALIASES = {
    "del": "delete",
    "control": "ctrl",
    "lctrl": "ctrl",
    "rctrl": "ctrl",
    "lalt": "alt",
    "ralt": "alt",
    "lshift": "shift",
    "rshift": "shift",
    "esc": "escape",
    "win": "cmd",
    "windows": "cmd",
    "super": "cmd",
}


def _canonicalize_combo(key_combo: str) -> tuple[list[str], frozenset[str]]:
    """Split and canonicalize key combo tokens for order-independent safety checking."""
    parts = [part.strip().lower() for part in key_combo.split("+")]
    if not parts or any(not p for p in parts):
        raise ValueError(f"Invalid key combo: {key_combo}")
    canonical = [_COMBO_TOKEN_ALIASES.get(p, p) for p in parts]
    return parts, frozenset(canonical)

def _parse_key(key_name: str) -> Union[Key, KeyCode]:
    """Map string names to pynput key objects."""
    key_map = {
        "enter": Key.enter,
        "return": Key.enter,
        "tab": Key.tab,
        "backspace": Key.backspace,
        "delete": Key.delete,
        "del": Key.delete,
        "escape": Key.esc,
        "esc": Key.esc,
        "space": Key.space,
        "caps_lock": Key.caps_lock,
        "capslock": Key.caps_lock,
        "up": Key.up,
        "down": Key.down,
        "left": Key.left,
        "right": Key.right,
        "home": Key.home,
        "end": Key.end,
        "pageup": Key.page_up,
        "page_up": Key.page_up,
        "pagedown": Key.page_down,
        "page_down": Key.page_down,
        "insert": Key.insert,
        "ins": Key.insert,
        "ctrl": Key.ctrl,
        "control": Key.ctrl,
        "alt": Key.alt,
        "shift": Key.shift,
        "win": Key.cmd,
        "windows": Key.cmd,
        "cmd": Key.cmd,
        "super": Key.cmd,
        "print_screen": Key.print_screen,
        "prtsc": Key.print_screen,
        "scroll_lock": Key.scroll_lock,
        "num_lock": Key.num_lock,
        "pause": Key.pause,
        "menu": Key.menu,
    }
    for i in range(1, 13):
        key_map[f"f{i}"] = getattr(Key, f"f{i}")

    norm_key = key_name.lower().strip()
    if norm_key in key_map:
        return key_map[norm_key]

    if len(norm_key) == 1:
        return KeyCode.from_char(norm_key)

    raise ValueError(f"Unsupported key: {key_name}")

def _randomized_delay(interval: float):
    """Wait for an interval with +/- 30% jitter."""
    jitter = interval * 0.3
    delay = random.uniform(interval - jitter, interval + jitter)
    time.sleep(max(0.001, delay))

def type_text(text: str, interval: float = 0.03) -> str:
    """Type text character by character with randomized delays."""
    logger.info(f"Typing text (length: {len(text)})")
    for char in text:
        keyboard.type(char)
        _randomized_delay(interval)
    return f"Successfully typed {len(text)} characters."


async def type_text_async(text: str, interval: float = 0.03) -> str:
    """Non-blocking async typing with randomized delays."""
    logger.info(f"Typing text async (length: {len(text)})")
    jitter = interval * 0.3
    for char in text:
        keyboard.type(char)
        delay = random.uniform(interval - jitter, interval + jitter)
        await asyncio.sleep(max(0.001, delay))
    return f"Successfully typed {len(text)} characters."


def press_key(key_combo: str) -> str:
    """Parse and execute key combos like 'ctrl+a'."""
    parts, canonical_set = _canonicalize_combo(key_combo)
    normalized_combo = "+".join(parts)
    if normalized_combo in BLOCKED_KEY_COMBOS or canonical_set in BLOCKED_KEY_SETS:
        raise ValueError(f"Blocked key combo: {key_combo}")

    logger.info(f"Pressing key combo: {key_combo}")
    keys_to_press = [_parse_key(k) for k in parts]

    with keyboard.pressed(*keys_to_press[:-1]):
        keyboard.press(keys_to_press[-1])
        keyboard.release(keys_to_press[-1])

    return f"Successfully pressed {key_combo}"

def press_hotkey(*keys: str) -> str:
    """Press multiple keys simultaneously."""
    combo = "+".join(keys).lower()
    return press_key(combo)
