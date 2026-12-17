import os
from pathlib import Path
from applygenie import __version__

APP_NAME = "ApplyGenie"
APP_VERSION = __version__

# Directories
_env_data_dir = os.getenv("APPLYGENIE_DATA_DIR")
DATA_DIR = Path(_env_data_dir) if _env_data_dir else Path.home() / ".applygenie"
PROFILE_PATH = DATA_DIR / "profile.json"
DATABASE_PATH = DATA_DIR / "applygenie.db"
RESUMES_DIR = DATA_DIR / "resumes"
LOGS_DIR = DATA_DIR / "logs"
EXPORTS_DIR = DATA_DIR / "exports"
SCRAPES_DIR = DATA_DIR / "scrapes"
BROWSER_DATA_DIR = DATA_DIR / "browser_data"

# Desktop automation safety
MAX_ACTIONS_PER_MINUTE = 30
MIN_ACTION_DELAY = 0.5
SCREENSHOT_QUALITY = 70
SCREENSHOT_MAX_WIDTH = 1920
BLOCKED_KEY_COMBOS = {"alt+f4", "ctrl+alt+delete"}
BLOCKED_KEY_SETS = (
    frozenset({"alt", "f4"}),
    frozenset({"ctrl", "alt", "delete"}),
)
FAILSAFE_ENABLED = True

# Scraper configuration
SCRAPER_TIMEOUT = float(os.getenv("APPLYGENIE_SCRAPER_TIMEOUT", "20.0"))
SCRAPER_MAX_RETRIES = int(os.getenv("APPLYGENIE_SCRAPER_RETRIES", "3"))
SCRAPER_RATE_LIMIT_DELAY = float(os.getenv("APPLYGENIE_SCRAPER_DELAY", "0.5"))
SCRAPER_CONCURRENCY = int(os.getenv("APPLYGENIE_SCRAPER_CONCURRENCY", "5"))
SCRAPER_ALLOW_PRIVATE_URLS = os.getenv("APPLYGENIE_ALLOW_PRIVATE_URLS", "false").lower() in ("true", "1", "yes")

# Browser automation
BROWSER_HEADLESS = os.getenv("APPLYGENIE_BROWSER_HEADLESS", "false").lower() in ("true", "1", "yes")
BROWSER_TIMEOUT = int(os.getenv("APPLYGENIE_BROWSER_TIMEOUT", "30000"))
BROWSER_DEFAULT_VIEWPORT = {"width": 1280, "height": 800}
BROWSER_CHANNEL = os.getenv("APPLYGENIE_BROWSER_CHANNEL", "").strip()

# Application tracker
TRACKER_EXPORT_FORMATS = {"json", "csv"}


def ensure_data_dirs():
    """Ensure all required data directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESUMES_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    SCRAPES_DIR.mkdir(parents=True, exist_ok=True)
    BROWSER_DATA_DIR.mkdir(parents=True, exist_ok=True)


ensure_data_dirs()
