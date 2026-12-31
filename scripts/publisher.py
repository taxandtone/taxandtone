import os
import time
from pathlib import Path

import requests

GRAPH_VERSION = "v24.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


def upload_asset_to_github_release(file_path: Path, tag_name: str, content_type: str = "video/mp4") -> str:
    """Host an MP4 or JPG asset on a public GitHub Release (zero Cloudinary)."""
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        raise RuntimeError("Missing GITHUB_TOKEN or GITHUB_REPOSITORY for temporary media hosting")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    rel_resp = requests.post(
        f"https://api.github.com/repos/{repo}/releases",
        headers=headers,
        json={
            "tag_name": tag_name,
            "name": f"Media {tag_name}",
            "body": "Automated media upload for Instagram publishing.",
            "draft": False,
            "prerelease": True,
        },
        timeout=30,
    )
    if rel_resp.status_code == 422:
        rel_resp = requests.get(
            f"https://api.github.com/repos/{repo}/releases/tags/{tag_name}",
            headers=headers,
            timeout=30,
        )
    rel_resp.raise_for_status()
    upload_url = rel_resp.json()["upload_url"].split("{")[0]

    with file_path.open("rb") as f:
        asset_resp = requests.post(
            f"{upload_url}?name={file_path.name}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": content_type,
            },
            data=f,
            timeout=120,
        )
    asset_resp.raise_for_status()
    return asset_resp.json()["browser_download_url"]


def upload_to_github_release(file_path: Path, tag_name: str) -> str:
    return upload_asset_to_github_release(file_path, tag_name, content_type="video/mp4")


def _wait_for_container(creation_id: str, token: str, max_wait: int = 180) -> None:
    waited = 0
    while waited < max_wait:
        resp = requests.get(
            f"{GRAPH_BASE}/{creation_id}",
            params={"fields": "status_code", "access_token": token},
            timeout=20,
        )
        resp.raise_for_status()
        status = resp.json().get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram container {creation_id} failed with status={status}: {resp.text}")
        time.sleep(6)
        waited += 6
    raise RuntimeError(f"Timed out waiting for Instagram container {creation_id}")


def publish_instagram_story(video_url: str) -> dict:
    token = os.environ["META_PAGE_TOKEN"]
    ig_user_id = os.environ["IG_USER_ID"]

    create = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "media_type": "STORIES",
            "video_url": video_url,
            "access_token": token,
        },
        timeout=30,
    )
    create.raise_for_status()
    creation_id = create.json()["id"]
    _wait_for_container(creation_id, token)

    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    pub.raise_for_status()
    return pub.json()


def publish_instagram_reel(video_url: str, caption: str, cover_url: str | None = None) -> dict:
    token = os.environ["META_PAGE_TOKEN"]
    ig_user_id = os.environ["IG_USER_ID"]

    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }
    if cover_url:
        payload["cover_url"] = cover_url

    create = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data=payload,
        timeout=30,
    )
    create.raise_for_status()
    creation_id = create.json()["id"]
    _wait_for_container(creation_id, token)

    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    pub.raise_for_status()
    return pub.json()


def post_first_comment(media_id: str, message: str) -> dict:
    """Post an engaging first comment on a newly published Reel with retry & full Meta error logging."""
    token = os.environ["META_PAGE_TOKEN"]
    last_err = None
    for attempt, wait_s in enumerate((8, 12, 15), start=1):
        time.sleep(wait_s)
        resp = requests.post(
            f"{GRAPH_BASE}/{media_id}/comments",
            data={"message": message, "access_token": token},
            timeout=30,
        )
        if resp.status_code == 200:
            return resp.json()
        last_err = f"HTTP {resp.status_code}: {resp.text}"
        print(f"[FIRST COMMENT] Attempt {attempt} failed for {media_id}: {last_err}")
        # Do not keep retrying permanent permission/OAuth errors
        if any(k in resp.text for k in ("OAuthException", "permission", "(#10)", "(#200)")):
            break
    raise RuntimeError(f"First comment failed: {last_err}")
