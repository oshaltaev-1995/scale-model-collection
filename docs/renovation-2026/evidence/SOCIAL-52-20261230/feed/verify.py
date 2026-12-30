"""Public read-only checks on either local fixture. No account or cookie needed."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import httpx


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def verify(port):
    pack = json.loads(Path(__file__).with_name("stories.json").read_text())
    stories = {s["body"]: s for s in pack["posts"]}
    posts = set()
    images = set()
    dates = set()
    cards = set()
    host = "localhost" if port == 24832 else "127.0.0.1"
    with httpx.Client(
        base_url=f"http://{host}:{port}",
        follow_redirects=False,
        trust_env=False,
        timeout=10,
    ) as client:
        for author in pack["authors"]:
            handle = author["handle"]
            check(re.fullmatch("[a-z0-9-]+", handle), "Invalid demo author")
            res = client.get("/api/v1/public-profiles/" + handle + "/posts")
            check(res.status_code == 200, f"Unavailable profile {handle}")
            rows = res.json()["items"]
            check(len(rows) == 6, "Expected six stories per demo author")
            for post in rows:
                check(post["id"] not in posts, "Repeated ID")
                posts.add(post["id"])
                dates.add(post["created_at"][:10])
                story = stories.pop(post["body"])
                check(
                    story["handle"] == post["author"]["handle"] == handle,
                    "Unexpected author",
                )
                (link,) = post["linked_objects"]
                check(
                    link["kind"] == "catalogue_item"
                    and link["state"] == "available"
                    and link["route"] == "/catalogue/items/" + story["card"],
                    "Broken model reference",
                )
                cards.add(story["card"])
                check(
                    len(post["media"]) == int(bool(story["picture"])),
                    "Wrong media count",
                )
                for picture in post["media"]:
                    check(picture["state"] == "ready", "Media not ready")
                    path = picture["image"]["url"]
                    check(
                        re.fullmatch("/api/v1/fixture-preview/[a-zA-Z0-9_-]+", path),
                        "Nonlocal media url",
                    )
                    response = client.get(path)
                    content = response.content
                    check(
                        response.status_code == 200
                        and content[:4] == b"RIFF"
                        and content[8:12] == b"WEBP",
                        "Unreadable media",
                    )
                    images.add(sha256(content).digest())
    check(
        not stories and len(images) == 54 and len(cards) == len(posts) == 72,
        "Wrong story count",
    )
    print(
        f"{port} | 12 profiles | {len(posts)} posts | {len(cards)} linked models | {len(images)} distinct previews | {len(dates)} dates"
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument(
        "ports", type=int, choices=[24828, 24829, 24832, 24833], nargs="+"
    )
    for port in args.parse_args().ports:
        verify(port)
