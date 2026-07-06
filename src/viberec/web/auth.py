import base64
from io import BytesIO

import qrcode
import requests

from viberec import settings


def request_qrcode():
    response = requests.get(settings.QR_GENERATE_URL, headers=settings.HTTP_HEADERS)
    if response.status_code == 200:
        data = response.json()
        if data["code"] == 0:
            return data["data"]["url"] + "main-fe-header", data["data"]["qrcode_key"]
    return None, None


def qrcode_to_base64(url):
    if not url:
        return None
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill="black", back_color="white")
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


def poll_qrcode(qrcode_key):
    response = requests.get(
        settings.QR_POLL_URL,
        params={"qrcode_key": qrcode_key},
        headers=settings.HTTP_HEADERS,
    )
    if response.status_code != 200:
        return None, None, None, None

    data = response.json()
    code = data["data"]["code"]
    if code == 0:
        cookie_data = response.cookies.get_dict()
        cookie_str = "; ".join(f"{k}={v}" for k, v in cookie_data.items())
        cookie_str = "buvid3=1; " + cookie_str
        return code, data["data"]["timestamp"], data["data"]["url"], cookie_str
    return code, None, None, None
