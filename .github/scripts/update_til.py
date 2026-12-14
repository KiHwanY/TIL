"""블로그 RSS에서 새 글을 찾아 TIL README의 알맞은 목록에 추가한다.

- README에 이미 있는 글 번호 중 가장 큰 번호보다 새 글만 본다.
  (예전 글을 일부러 뺐다면 다시 들어오지 않는다)
- 카테고리로 나눈다.
  [ AI ]/...      -> 🤖 AI Agent · Vibe Coding (최신 글이 위)
  [ Memoir ]      -> 🗂️ Memoirs (오래된 글이 위, 새 글은 아래에 붙인다)
  [ Project ]/... -> 📌 Project (오래된 글이 위)
  그 밖의 개발 글은 글 하나하나 넣지 않고, 처음 보는 하위 카테고리면 Tech Stack 맨 위에 카테고리 링크를 추가한다.
  독서 리뷰·생각 글은 넣지 않는다.
- 제목 앞의 말머리("[AI Agent] ", "[ MEMORY ] ")는 뺀다.
"""
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BLOG = "https://drg2524.tistory.com"
README = "README.md"
SKIP_CATEGORIES = ("[ My Bookshelf ]", "☁️ 문득 든 생각", "국비지원&취업")
SECTION_BY_CATEGORY = (("[ AI ]", "AI", "top"), ("[ Memoir ]", "MEMOIRS", "bottom"), ("[ Project ]", "PROJECT", "bottom"))


def fetch_items():
    for attempt in range(1, 4):  # 티스토리가 가끔 늦게 응답해서 세 번까지 다시 시도한다
        try:
            req = urllib.request.Request(f"{BLOG}/rss", headers={"Accept": "text/xml", "User-Agent": "til-readme-bot"})
            with urllib.request.urlopen(req, timeout=60) as res:
                root = ET.fromstring(res.read())
            break
        except Exception as e:
            print(f"RSS 읽기 실패 ({attempt}/3): {e}")
            if attempt == 3:
                raise
            time.sleep(10)
    items = []
    for item in root.iter("item"):
        link = item.findtext("link").strip()
        num = re.search(r"/(\d+)$", link)
        cats = [c.text or "" for c in item.findall("category")]
        items.append({"num": int(num.group(1)) if num else 0, "link": link,
                      "title": item.findtext("title").strip(), "category": cats[0] if cats else ""})
    return sorted(items, key=lambda i: i["num"])  # 오래된 글부터 처리


def clean_title(title):
    return re.sub(r"^\[[^\]]*\]\s*", "", title).strip()


def category_url(category):
    return f"{BLOG}/category/" + urllib.parse.quote(category, safe="/")


def add_line(text, name, line, where):
    m = re.search(rf"<!-- {name}:START -->\n(.*?)<!-- {name}:END -->", text, re.S)
    body = m.group(1)
    body = line + "\n" + body if where == "top" else body + line + "\n"
    return text[: m.start(1)] + body + text[m.end(1):]


def main():
    with open(README, encoding="utf-8") as f:
        text = f.read()
    seen = max(map(int, re.findall(rf"{re.escape(BLOG)}/(\d+)\)", text)), default=0)
    changed = []
    for item in fetch_items():
        cat = item["category"]
        if item["num"] <= seen or cat.startswith(SKIP_CATEGORIES):
            continue
        for prefix, name, where in SECTION_BY_CATEGORY:
            if cat.startswith(prefix):
                text = add_line(text, name, f"- [ {clean_title(item['title'])} ]({item['link']})", where)
                changed.append(f"{name}: {item['num']}")
                break
        else:
            url = category_url(cat)
            if "/" in cat and f"({url})" not in text:
                label = cat.split("/", 1)[1].strip()
                text = add_line(text, "TECH", f"- [ {label} ]({url})", "top")
                changed.append(f"TECH: {label}")
    if changed:
        with open(README, "w", encoding="utf-8") as f:
            f.write(text)
        print("README updated:", ", ".join(changed))
    else:
        print("No changes")


if __name__ == "__main__":
    main()
