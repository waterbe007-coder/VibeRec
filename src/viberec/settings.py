from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent.parent

UI_PAGES = PACKAGE_ROOT / "ui" / "pages"
UI_ASSETS = PACKAGE_ROOT / "ui" / "assets"
COVERS_DIR = UI_ASSETS / "covers"

VAR_DIR = PROJECT_ROOT / "var"
SESSION_DIR = VAR_DIR / "session"
CACHE_DIR = VAR_DIR / "cache"
MODEL_DIR = VAR_DIR / "models"

SESSION_FILE = SESSION_DIR / "cookie.txt"
WATCH_LOG_CACHE = CACHE_DIR / "watch_log.json"
TRENDING_CACHE = CACHE_DIR / "trending.json"
FEED_CACHE = CACHE_DIR / "feed.json"

MODEL_WEIGHTS = MODEL_DIR / "model.weights.h5"
PROCESSOR_FILE = MODEL_DIR / "processor.pkl"
METRICS_CHART = MODEL_DIR / "metrics.png"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

QR_GENERATE_URL = (
    "https://passport.bilibili.com/x/passport-login/web/qrcode/generate"
)
QR_POLL_URL = "https://passport.bilibili.com/x/passport-login/web/qrcode/poll"

APP_HOST = "127.0.0.1"
APP_PORT = 9200


def ensure_dirs():
    for path in (SESSION_DIR, CACHE_DIR, MODEL_DIR, COVERS_DIR):
        path.mkdir(parents=True, exist_ok=True)
