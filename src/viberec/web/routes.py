import os
from urllib.parse import urlparse

import requests
from flask import jsonify, render_template, request

from viberec import settings
from viberec.fetchers.watch_log import fetch_profile, fetch_watch_log
from viberec.ml.ranker import VideoRanker
from viberec.web.auth import poll_qrcode, qrcode_to_base64, request_qrcode

COVERS_URL_PREFIX = "/assets/covers"
_ranker = None
_cookie_str = ""
_headers = dict(settings.HTTP_HEADERS)


def _download_cover(image_url):
    settings.ensure_dirs()
    parsed_url = urlparse(image_url)
    file_name = os.path.basename(parsed_url.path)
    dest = settings.COVERS_DIR / file_name
    if dest.exists() and dest.stat().st_size > 0:
        return
    try:
        response = requests.get(image_url, headers=_headers, timeout=10)
    except requests.exceptions.RequestException as e:
        print("封面下载失败：", e)
        return
    if response.status_code == 200:
        dest.write_bytes(response.content)
    else:
        print("封面下载失败，状态码:", response.status_code)


def _local_cover_path(remote_url):
    parsed_url = urlparse(remote_url)
    file_name = os.path.basename(parsed_url.path)
    return os.path.normpath(f"{COVERS_URL_PREFIX}/{file_name}").replace("\\", "/")


def _trim_tags(video):
    trimmed = []
    for tag in video["tag"]:
        if len(tag) <= 8 and len(trimmed) < 2:
            trimmed.append(tag)
    video["tag"] = trimmed


def _ensure_cookie():
    global _cookie_str, _headers
    if settings.SESSION_FILE.exists():
        _cookie_str = settings.SESSION_FILE.read_text(encoding="utf-8").strip()
        _headers["Cookie"] = _cookie_str
    return _cookie_str


def index():
    global _cookie_str, _headers
    if settings.SESSION_FILE.exists():
        _ensure_cookie()
        return studio()
    return signin()


def signin():
    url, qrcode_key = request_qrcode()
    qr_base64 = qrcode_to_base64(url)
    if url and qrcode_key:
        return render_template(
            "signin.html", qr_code=qr_base64, qrcode_key=qrcode_key
        )
    return "二维码生成失败，请刷新重试。", 500


def auth_poll():
    global _headers, _cookie_str
    qrcode_key = request.args.get("qrcode_key")
    if not qrcode_key:
        return jsonify({"error": "Missing qrcode_key"}), 400

    status, timestamp, url, cookies = poll_qrcode(qrcode_key)
    if status == 86101:
        return jsonify({"status": "not scanned"}), 200
    if status == 86038:
        return jsonify({"error": "QR code expired"}), 400
    if status == 86090:
        return jsonify({"status": "scanned but not confirmed"}), 200
    if status == 0:
        settings.ensure_dirs()
        settings.SESSION_FILE.write_text(cookies, encoding="utf-8")
        _cookie_str = cookies
        _headers["Cookie"] = cookies
        return jsonify(
            {
                "status": "login success",
                "timestamp": timestamp,
                "url": url,
                "cookies": cookies,
            }
        ), 200


def studio():
    cookie = _ensure_cookie()
    if not cookie:
        return signin()

    profile = fetch_profile(cookie) or {}
    avatar_url = "/assets/img/avatar.jpg"
    if profile.get("face"):
        _download_cover(profile["face"])
        avatar_url = _local_cover_path(profile["face"])

    history_info = fetch_watch_log(cookie, 10)
    for info in history_info:
        _download_cover(info["pic"])
        info["pic"] = _local_cover_path(info["pic"])
        _trim_tags(info)
    return render_template(
        "studio.html",
        history_info=history_info,
        avatar_url=avatar_url,
        username=profile.get("uname", ""),
    )


def auth_signout():
    global _cookie_str, _ranker
    if settings.SESSION_FILE.exists():
        settings.SESSION_FILE.unlink()
    _cookie_str = ""
    _headers.pop("Cookie", None)
    _ranker = None
    return jsonify({"success": True})


def api_suggest_trending():
    global _ranker
    cookie = _ensure_cookie()
    if not cookie:
        return jsonify({"error": "未登录"}), 401
    if _ranker is None:
        _ranker = VideoRanker(cookie)
    res = _ranker.suggest("hot", 8)
    for info in res:
        _download_cover(info["pic"])
        info["pic"] = _local_cover_path(info["pic"])
    return jsonify(res)


def api_suggest_discover():
    global _ranker
    cookie = _ensure_cookie()
    if not cookie:
        return jsonify({"error": "未登录"}), 401
    if _ranker is None:
        _ranker = VideoRanker(cookie)
    res = _ranker.suggest("discover", 8)
    for info in res:
        _download_cover(info["pic"])
        info["pic"] = _local_cover_path(info["pic"])
    return jsonify(res)
