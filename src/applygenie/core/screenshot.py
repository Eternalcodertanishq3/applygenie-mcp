import base64
import io
import logging
from pathlib import Path

import mss
from PIL import Image

from applygenie.config import SCREENSHOT_MAX_WIDTH, SCREENSHOT_QUALITY
from applygenie.utils.image import compress_image

logger = logging.getLogger(__name__)


def capture_screenshot(monitor: int = 0, file_path: str | None = None) -> tuple[str, dict]:
    """Capture a screenshot and return as (base64_encoded_jpeg, metadata_dict).

    Args:
        monitor: Monitor index. 0 = all monitors combined, 1 = primary, 2+ = secondary.
        file_path: Optional file path to save the JPEG image on disk.

    Returns:
        Tuple of (base64 encoded JPEG string, metadata dict with width/height/monitor info)
    """
    is_placeholder = False
    try:
        sct_factory = getattr(mss, "MSS", mss.mss)
        with sct_factory() as sct:
            monitors = sct.monitors
            if monitor >= len(monitors):
                monitor = 0  # fallback to all monitors

            screenshot = sct.grab(monitors[monitor])
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
            total_monitors = len(monitors) - 1
    except Exception as e:
        logger.warning(f"mss screen capture failed: {e}. Falling back to PIL ImageGrab.")
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab(all_screens=True)
            total_monitors = 1
        except Exception as e2:
            logger.warning(f"Desktop screenshot unavailable in current session context ({e2}). Generating placeholder.")
            img = Image.new("RGB", (1920, 1080), color=(25, 25, 30))
            is_placeholder = True
            total_monitors = 1

    original_size = img.size
    jpeg_bytes = compress_image(img, max_width=SCREENSHOT_MAX_WIDTH, quality=SCREENSHOT_QUALITY)
    encoded_img = Image.open(io.BytesIO(jpeg_bytes))
    encoded_size = encoded_img.size
    b64 = base64.b64encode(jpeg_bytes).decode("utf-8")

    saved_path = None
    if file_path:
        out_path = Path(file_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(jpeg_bytes)
        saved_path = str(out_path)

    metadata = {
        "monitor": monitor,
        "original_width": original_size[0],
        "original_height": original_size[1],
        "encoded_width": encoded_size[0],
        "encoded_height": encoded_size[1],
        "total_monitors": total_monitors,
        "is_placeholder": is_placeholder,
        "file_path": saved_path,
    }

    logger.info(f"Screenshot captured: monitor={monitor}, size={encoded_size}")
    return b64, metadata



def get_screen_info() -> dict:
    """Get information about all connected monitors."""
    try:
        sct_factory = getattr(mss, "MSS", mss.mss)
        with sct_factory() as sct:
            return {
                "total_monitors": len(sct.monitors) - 1,
                "monitors": [
                    {
                        "index": i,
                        "left": m["left"],
                        "top": m["top"],
                        "width": m["width"],
                        "height": m["height"],
                    }
                    for i, m in enumerate(sct.monitors)
                ],
            }
    except Exception as e:
        logger.warning(f"get_screen_info failed with mss: {e}. Returning default monitor.")
        return {
            "total_monitors": 1,
            "monitors": [
                {
                    "index": 0,
                    "left": 0,
                    "top": 0,
                    "width": 1920,
                    "height": 1080,
                }
            ],
        }
