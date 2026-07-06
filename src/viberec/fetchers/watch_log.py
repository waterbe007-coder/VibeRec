import json

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from viberec import settings


def _session_with_retries(
    retries=5, backoff_factor=0.3, status_forcelist=(500, 502, 504)
):
    session = requests.Session()
    retry = Retry(
        total=retries,
        read=retries,
        connect=retries,
        backoff_factor=backoff_factor,
        status_forcelist=status_forcelist,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def _fetch_favorites(user_mid, headers, maxcnt=20):
    all_videos = []
    session = _session_with_retries()
    folders_url = "https://api.bilibili.com/x/v3/fav/folder/created/list-all"
    params = {"up_mid": user_mid, "jsonp": "jsonp"}
    try:
        response = session.get(folders_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"获取收藏夹列表失败：{e}")
        return None

    folders_info = response.json()
    if folders_info["code"] != 0:
        print(f"获取收藏夹列表失败，错误信息：{folders_info.get('message', '')}")
        return None

    folders = folders_info["data"]["list"]
    print(f"找到 {len(folders)} 个收藏夹")

    for folder in folders:
        folder_id = folder["id"]
        folder_title = folder["title"]
        print(f"正在获取收藏夹 '{folder_title}' (ID: {folder_id}) 的视频")

        page_num = 1
        page_size = 20
        while True:
            resources_url = "https://api.bilibili.com/x/v3/fav/resource/list"
            params = {
                "media_id": folder_id,
                "pn": page_num,
                "ps": page_size,
                "keyword": "",
                "order": "mtime",
                "jsonp": "jsonp",
            }
            try:
                response = session.get(
                    resources_url, headers=headers, params=params, timeout=10
                )
                response.raise_for_status()
            except requests.exceptions.RequestException as e:
                print(f"获取收藏夹 '{folder_title}' 视频失败：{e}")
                break

            resources_info = response.json()
            if resources_info["code"] != 0:
                print(
                    f"获取收藏夹 '{folder_title}' 视频失败，错误信息：{resources_info.get('message', '')}"
                )
                break

            resources = resources_info["data"]["medias"]
            if not resources:
                print(f"收藏夹 '{folder_title}' 没有更多视频")
                break
            for media in resources:
                video = {
                    "bvid": media["bvid"],
                    "title": media["title"],
                    "pic": media["cover"],
                    "author": media["upper"]["name"],
                    "view": media["cnt_info"]["play"],
                    "like": None,
                    "favorite": None,
                    "coin": media["cnt_info"]["collect"],
                    "share": None,
                    "duration": None,
                    "progress": None,
                    "tag": [],
                    "isfaved": 1,
                    "isliked": 0,
                }
                detail_info_url = (
                    "https://api.bilibili.com/x/web-interface/view/detail?bvid="
                    + video["bvid"]
                )
                try:
                    response = session.get(detail_info_url, headers=headers, timeout=10)
                    response.raise_for_status()
                    video_detail = response.json()
                    if video_detail["code"] != 0:
                        print(video_detail["message"])
                        print(detail_info_url)
                        continue
                except requests.exceptions.RequestException as e:
                    print(f"请求详情信息失败：{e}")
                    continue

                video["duration"] = video_detail["data"]["View"]["duration"]
                video["progress"] = video["duration"] / 2
                video["tag"] = [tag["tag_name"] for tag in video_detail["data"]["Tags"]]
                video["like"] = video_detail["data"]["View"]["stat"]["like"]
                video["reply"] = video_detail["data"]["View"]["stat"]["reply"]
                video["favorite"] = video_detail["data"]["View"]["stat"]["favorite"]
                video["share"] = video_detail["data"]["View"]["stat"]["share"]

                all_videos.append(video)

                if maxcnt is not None and len(all_videos) >= maxcnt:
                    return all_videos
            print(f"已获取收藏夹 '{folder_title}' 的第 {page_num} 页视频")
            if resources_info["data"]["has_more"] == 0:
                break
            page_num += 1

    return all_videos


def _fetch_vote_data(cookie, headers=None):
    if headers is None:
        headers = {**settings.HTTP_HEADERS, "Cookie": cookie}

    session = _session_with_retries()

    try:
        response = session.get(
            "https://api.bilibili.com/x/web-interface/nav", headers=headers, timeout=10
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"请求导航信息失败：{e}")
        return None

    user_info = response.json()
    if user_info["code"] != 0:
        print(f"获取用户信息失败，错误信息：{user_info.get('message', '')}")
        return None

    user_mid = user_info["data"]["mid"]
    print(f"用户mid: {user_mid}")

    return _fetch_favorites(user_mid, headers)


def fetch_profile(cookie):
    headers = {**settings.HTTP_HEADERS, "Cookie": cookie}
    session = _session_with_retries()
    try:
        response = session.get(
            "https://api.bilibili.com/x/web-interface/nav", headers=headers, timeout=10
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"请求导航信息失败：{e}")
        return None

    info = response.json()
    if info.get("code") != 0:
        print(f"获取用户信息失败，错误信息：{info.get('message', '')}")
        return None

    data = info["data"]
    return {
        "mid": data.get("mid"),
        "uname": data.get("uname", ""),
        "face": data.get("face", ""),
    }


def fetch_watch_log(cookie, limit):
    headers = {**settings.HTTP_HEADERS, "Cookie": cookie}
    res = []
    count = 1
    page = 1

    fav_data = _fetch_vote_data(cookie, headers) or []
    res.extend(fav_data)
    print(f"已获取{len(res)}条收藏历史记录")

    while count <= limit:
        url = f"https://api.bilibili.com/x/v2/history?pn={page}"
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            videos_info = response.json()
            if videos_info["code"] != 0:
                print(videos_info["message"])
                print(url)
                break
        else:
            print(f"请求失败，状态码：{response.status_code}")
            break

        for video_info in videos_info["data"]:
            item = {
                "bvid": video_info["bvid"],
                "title": video_info["title"],
                "pic": video_info["pic"],
                "author": video_info["owner"]["name"],
                "view": video_info["stat"]["view"],
                "like": video_info["stat"]["like"],
                "favorite": video_info["stat"]["favorite"],
                "coin": video_info["stat"]["coin"],
                "share": video_info["stat"]["share"],
                "duration": video_info["duration"],
                "progress": video_info["progress"],
            }
            if video_info["progress"] == -1:
                item["progress"] = item["duration"]

            detail_url = (
                "https://api.bilibili.com/x/web-interface/view/detail?bvid="
                + video_info["bvid"]
            )
            response = requests.get(detail_url, headers=headers)
            if response.status_code == 200:
                video_detail = response.json()
                if video_detail["code"] != 0:
                    print(video_detail["message"])
                    print(detail_url)
                    continue
            else:
                print(f"请求失败，状态码：{response.status_code}")

            item["tag"] = [tag["tag_name"] for tag in video_detail["data"]["Tags"]]
            item["isfaved"] = 1 if video_info["favorite"] else 0

            like_url = (
                "https://api.bilibili.com/x/web-interface/archive/has/like"
                f"?aid={video_info['stat']['aid']}"
            )
            response = requests.get(like_url, headers=headers)
            if response.status_code == 200:
                video_detail = response.json()
                if video_detail["code"] != 0:
                    print(video_detail["message"])
                    print(like_url)
                    continue
            else:
                print(f"请求失败，状态码：{response.status_code}")
            item["isliked"] = video_detail["data"]

            res.append(item)
            count += 1
            print(f"已获取{count}条历史记录")
            if count > limit:
                break
        page += 1

        settings.ensure_dirs()
        with open(settings.WATCH_LOG_CACHE, "w", encoding="utf-8") as json_file:
            json.dump(res, json_file, indent=4, ensure_ascii=False)

    return res
