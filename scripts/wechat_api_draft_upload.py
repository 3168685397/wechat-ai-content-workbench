import argparse
import json
import mimetypes
import re
import sys
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settings import load_env


DEFAULT_DRAFT_DIR = ROOT / "drafts" / "A005-50plus-skirt"
DEFAULT_RESULT = ROOT / "data" / "a005_wechat_api_draft_result.json"

TITLE = "50+女人穿裙子，真正显贵的不是花色，而是这4个细节"
AUTHOR = "春江绿了水暖"
DIGEST = "50+穿半身裙想显贵，别只看花色。裙长、花色、腰线和鞋子这4个细节选对了，普通人也能穿得利落又提气色。"


def request_json(method, url, payload=None, headers=None, timeout=60):
    data = None
    final_headers = headers or {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        final_headers = {"Content-Type": "application/json; charset=utf-8", **final_headers}
    req = urllib.request.Request(url, data=data, headers=final_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            return json.loads(body)
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {body}") from error


def upload_multipart(url, field_name, file_path, extra_fields=None, timeout=120):
    boundary = "----codex-wechat-" + uuid.uuid4().hex
    parts = []
    extra_fields = extra_fields or {}
    for key, value in extra_fields.items():
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode())
        parts.append(str(value).encode("utf-8"))
        parts.append(b"\r\n")

    filename = file_path.name
    content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode()
    )
    parts.append(f"Content-Type: {content_type}\r\n\r\n".encode())
    parts.append(file_path.read_bytes())
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {body}") from error


def assert_wechat_ok(data, context):
    errcode = data.get("errcode")
    if errcode not in (None, 0):
        raise RuntimeError(f"{context} failed: {json.dumps(data, ensure_ascii=False)}")
    return data


def get_access_token(api_base, appid, appsecret):
    query = urllib.parse.urlencode(
        {
            "grant_type": "client_credential",
            "appid": appid,
            "secret": appsecret,
        }
    )
    data = request_json("GET", f"{api_base}/cgi-bin/token?{query}")
    assert_wechat_ok(data, "get access_token")
    token = data.get("access_token")
    if not token:
        raise RuntimeError(f"No access_token returned: {json.dumps(data, ensure_ascii=False)}")
    return token


def upload_inline_image(api_base, token, image_path):
    url = f"{api_base}/cgi-bin/media/uploadimg?access_token={urllib.parse.quote(token)}"
    data = upload_multipart(url, "media", image_path)
    assert_wechat_ok(data, f"upload inline image {image_path.name}")
    image_url = data.get("url")
    if not image_url:
        raise RuntimeError(f"No image url returned: {json.dumps(data, ensure_ascii=False)}")
    return image_url


def upload_cover_material(api_base, token, image_path):
    query = urllib.parse.urlencode({"access_token": token, "type": "image"})
    url = f"{api_base}/cgi-bin/material/add_material?{query}"
    data = upload_multipart(url, "media", image_path)
    assert_wechat_ok(data, f"upload cover image {image_path.name}")
    media_id = data.get("media_id")
    if not media_id:
        raise RuntimeError(f"No cover media_id returned: {json.dumps(data, ensure_ascii=False)}")
    return media_id


def normalize_html_for_wechat(draft_dir, html):
    soup = BeautifulSoup(html, "html.parser")
    image_paths = []
    for img in soup.find_all("img"):
        src = img.get("src", "").strip()
        if not src or re.match(r"^https?://", src):
            continue
        image_path = (draft_dir / src).resolve()
        if not image_path.exists():
            raise FileNotFoundError(f"Inline image missing: {image_path}")
        image_paths.append((img, image_path))
    return soup, image_paths


def add_draft(api_base, token, article):
    url = f"{api_base}/cgi-bin/draft/add?access_token={urllib.parse.quote(token)}"
    data = request_json("POST", url, {"articles": [article]})
    assert_wechat_ok(data, "draft/add")
    media_id = data.get("media_id")
    if not media_id:
        raise RuntimeError(f"No draft media_id returned: {json.dumps(data, ensure_ascii=False)}")
    return media_id, data


def write_result(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Upload A005 to WeChat Official Account draft box via API only.")
    parser.add_argument("--draft-dir", default=str(DEFAULT_DRAFT_DIR))
    parser.add_argument("--result", default=str(DEFAULT_RESULT))
    parser.add_argument("--yes", action="store_true", help="Required to call WeChat API.")
    args = parser.parse_args()

    values = load_env()
    appid = values.get("WECHAT_APPID", "").strip()
    appsecret = values.get("WECHAT_APPSECRET", "").strip()
    api_base = values.get("WECHAT_API_BASE", "https://api.weixin.qq.com").strip().rstrip("/")
    draft_only = values.get("WECHAT_DRAFT_ONLY", "true").strip().lower() in {"1", "true", "yes", "on"}

    if not args.yes:
        raise SystemExit("Refusing to call WeChat API without --yes.")
    if not draft_only:
        raise SystemExit("WECHAT_DRAFT_ONLY must be true. This script never publishes or mass-sends.")
    if not appid or not appsecret:
        raise SystemExit("WECHAT_APPID and WECHAT_APPSECRET must be configured in .env.")

    draft_dir = Path(args.draft_dir).resolve()
    article_html = draft_dir / "article.html"
    cover_image = draft_dir / "imgs" / "cover-final.png"
    if not article_html.exists():
        raise FileNotFoundError(article_html)
    if not cover_image.exists():
        raise FileNotFoundError(cover_image)

    html = article_html.read_text(encoding="utf-8")
    if "placeholder" in html.lower() or "WECHATIMGPH_" in html:
        raise RuntimeError("HTML still contains placeholder text.")

    token = get_access_token(api_base, appid, appsecret)
    soup, image_items = normalize_html_for_wechat(draft_dir, html)

    uploaded_images = []
    for img, image_path in image_items:
        image_url = upload_inline_image(api_base, token, image_path)
        img["src"] = image_url
        uploaded_images.append({"local_path": str(image_path), "wechat_url": image_url})
        time.sleep(0.2)

    cover_media_id = upload_cover_material(api_base, token, cover_image)
    content_html = str(soup)

    article = {
        "article_type": "news",
        "title": TITLE,
        "author": AUTHOR,
        "digest": DIGEST,
        "content": content_html,
        "thumb_media_id": cover_media_id,
        "show_cover_pic": 0,
        "need_open_comment": int(values.get("WECHAT_NEED_OPEN_COMMENT", "1") or "1"),
        "only_fans_can_comment": int(values.get("WECHAT_ONLY_FANS_CAN_COMMENT", "0") or "0"),
    }
    draft_media_id, raw_response = add_draft(api_base, token, article)

    result = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "article_id": "A005",
        "mode": "draft_only",
        "title": TITLE,
        "author": AUTHOR,
        "digest": DIGEST,
        "draft_media_id": draft_media_id,
        "cover_media_id": cover_media_id,
        "inline_images_uploaded": uploaded_images,
        "raw_response": raw_response,
        "forbidden_actions_not_called": ["freepublish/submit", "message/mass/sendall", "message/mass/send"],
    }
    result_path = Path(args.result).resolve()
    write_result(result_path, result)
    print(json.dumps({k: v for k, v in result.items() if k != "raw_response"}, ensure_ascii=False, indent=2))
    print(f"Result saved: {result_path}")


if __name__ == "__main__":
    main()
