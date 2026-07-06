import json

import requests

from viberec import settings


def fetch_home_feed(cookie, limit):
    url = "https://api.bilibili.com/x/web-interface/wbi/index/top/feed/rcmd"
    headers = {**settings.HTTP_HEADERS, "Cookie": cookie}
    res = []
    count = 1

    while count <= limit:
        try:
            response = requests.get(url, headers=headers, timeout=10)
        except requests.exceptions.RequestException as e:
            print(f"请求推荐流失败：{e}")
            break
        if response.status_code != 200:
            print(f"请求失败，状态码：{response.status_code}")
            break
        videos_info = response.json()
        if videos_info["code"] != 0:
            print(videos_info["message"])
            break

        for video_info in videos_info["data"]["item"]:
            if "bvid" not in video_info or "owner" not in video_info:
                continue
            item = {
                "bvid": video_info["bvid"],
                "title": video_info["title"],
                "pic": video_info["pic"],
                "author": video_info["owner"]["name"],
                "view": video_info["stat"]["view"],
                "like": video_info["stat"]["like"],
                "duration": video_info["duration"],
            }
            detail_url = (
                "https://api.bilibili.com/x/web-interface/view/detail?bvid="
                + video_info["bvid"]
            )
            try:
                response = requests.get(detail_url, headers=headers, timeout=10)
            except requests.exceptions.RequestException as e:
                print(f"请求详情失败：{e}")
                continue
            if response.status_code != 200:
                print(f"请求失败，状态码：{response.status_code}")
                continue
            video_detail = response.json()
            if video_detail["code"] != 0:
                print(video_detail["message"])
                continue

            item["tag"] = [tag["tag_name"] for tag in video_detail["data"]["Tags"]]
            item["favorite"] = video_detail["data"]["View"]["stat"]["favorite"]
            item["coin"] = video_detail["data"]["View"]["stat"]["coin"]
            item["share"] = video_detail["data"]["View"]["stat"]["share"]

            res.append(item)
            count += 1
            if count > limit:
                break

        settings.ensure_dirs()
        with open(settings.FEED_CACHE, "w", encoding="utf-8") as json_file:
            json.dump(res, json_file, indent=4, ensure_ascii=False)

    return res
