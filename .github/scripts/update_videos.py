"""유튜브 채널의 최근 영상으로 index.html 의 '最新影片' 칸을 다시 채운다.

videos.json 설정을 읽어:
  - 최근 영상 count 개 (pinned 에 든 영상은 빼고 셈)
  - 그 뒤에 pinned 영상
을 <!-- VIDEOS:START --> 와 <!-- VIDEOS:END --> 사이에 넣는다.
titles 에 이름을 적어 둔 영상은 그 이름(번체/한국어)을, 없으면 유튜브 제목을 그대로 쓴다.
유튜브 응답이 실패하면 아무것도 바꾸지 않고 끝낸다.
"""
import html
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[2]
INDEX = ROOT / "index.html"
CONFIG = ROOT / "videos.json"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
START, END = "<!-- VIDEOS:START -->", "<!-- VIDEOS:END -->"


def fetch_feed(channel_id):
    url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel_id
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (card-updater)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    out = []
    for e in root.findall("a:entry", NS):
        out.append({
            "id": e.find("yt:videoId", NS).text,
            "title": (e.find("a:title", NS).text or "").strip(),
            "date": e.find("a:published", NS).text[:10],
        })
    return out


def card(v, names):
    n = names.get(v["id"], {})
    y, m, d = v["date"].split("-") if v.get("date") else ("", "", "")
    zh = n.get("zh") or v.get("title") or ""
    ko = n.get("ko")
    dzh = n.get("date_zh") or (f"{y}.{m}.{d}" if y else "")
    dko = n.get("date_ko") or (f"{y}년 {int(m)}월 {int(d)}일" if y else "")
    e = lambda s: html.escape(s, quote=True)
    ko_t = f' data-ko="{e(ko)}"' if ko else ""
    return (
        f'        <a class="vid" href="https://www.youtube.com/watch?v={v["id"]}" target="_blank" rel="noopener">\n'
        f'          <div class="th"><img src="https://i.ytimg.com/vi/{v["id"]}/hqdefault.jpg" alt="" loading="lazy"></div>\n'
        f'          <b{ko_t}>{e(zh)}</b><span data-ko="{e(dko)}">{e(dzh)}</span></a>\n'
    )


def main():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    try:
        feed = fetch_feed(cfg["channel_id"])
    except Exception as ex:  # 유튜브가 잠깐 응답하지 않을 때가 있음
        print("유튜브 목록을 가져오지 못해 그대로 둡니다:", ex)
        return 0
    if not feed:
        print("영상이 없어 그대로 둡니다.")
        return 0
    pinned = cfg.get("pinned", [])
    recent = [v for v in feed if v["id"] not in pinned][: cfg.get("count", 3)]
    by_id = {v["id"]: v for v in feed}
    pins = [by_id.get(p, {"id": p}) for p in pinned]
    block = START + "\n" + "".join(card(v, cfg.get("titles", {})) for v in recent + pins) + "        " + END

    page = INDEX.read_text(encoding="utf-8")
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, page, count=1, flags=re.S)
    if new == page:
        print("바뀐 영상이 없습니다.")
        return 0
    INDEX.write_text(new, encoding="utf-8", newline="\n")
    print("영상 목록을 바꿨습니다:", ", ".join(v["id"] for v in recent + pins))
    return 0


if __name__ == "__main__":
    sys.exit(main())
