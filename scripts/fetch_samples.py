"""手动拉取样本数据，用于调试 fetchers。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from viberec.fetchers.home_feed import fetch_home_feed
from viberec.fetchers.trending import fetch_trending
from viberec.fetchers.watch_log import fetch_watch_log

if __name__ == "__main__":
    cookie = "your bilibili cookie"
    fetch_watch_log(cookie, 50)
    fetch_trending(cookie, 50)
    fetch_home_feed(cookie, 50)
