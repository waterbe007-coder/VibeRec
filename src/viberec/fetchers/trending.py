import json

import requests

from viberec import settings


def fetch_trending(cookie, limit):
    url = "https://api.bilibili.com/x/web-interface/popular/series/list"
    headers = {**settings.HTTP_HEADERS, "Cookie": cookie}
    res = []

    try:
        response = requests.get(url, headers=headers, timeout=10)
    except requests.exceptions.RequestException as e:
        print(f"请求热门榜失败：{e}")
        return res
    if response.status_code != 200:
        print(f"请求失败，状态码：{response.status_code}")
        return res
    videos_info = response.json()
    if videos_info["code"] != 0:
        print(videos_info["message"])
        return res

    page = videos_info["data"]["list"][0]["number"]
    count = 1

    while count <= limit:
        page_url = (
            "https://api.bilibili.com/x/web-interface/popular/series/one?number="
            + str(page)
        )
        try:
            response = requests.get(page_url, headers=headers, timeout=10)
        except requests.exceptions.RequestException as e:
            print(f"请求热门分期失败：{e}")
            break
        if response.status_code != 200:
            print(f"请求失败，状态码：{response.status_code}")
            break
        videos_info = response.json()
        if videos_info["code"] != 0:
            print(videos_info["message"])
            break

        for video_info in videos_info["data"]["list"]:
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
            res.append(item)
            count += 1
            if count > limit:
                break
        page -= 1
        if page == 0:
            break

        settings.ensure_dirs()
        with open(settings.TRENDING_CACHE, "w", encoding="utf-8") as json_file:
            json.dump(res, json_file, indent=4, ensure_ascii=False)

    return res
