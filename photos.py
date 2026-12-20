"""포스터에 넣을 실제 사진 후보를 찾는다. 사용 허락이 분명한 무료 사진만 쓴다.

1) Pixabay(PIXABAY_API_KEY, 무료 키: 로그인하면 https://pixabay.com/api/docs/ 에 보임) → 2) 키가 없거나 막히면 Openverse 의 CC0 사진(키 없음, 하루 10번)
(Pexels 는 2026-12 현재 새 키 발급이 멈춰 쓰지 않는다)
찾은 사진은 Gemini 가 보고 「표현과 어울리고 웃기거나 공감되는지, 무섭지 않은지」로 고르고 얼굴 위치를 알려 준다(글자가 얼굴을 가리지 않게).
마지막 선택은 사람이 한다. 연예인·방송 캡처 밈은 저작권·초상권 때문에 쓰지 않는다.
"""
from __future__ import annotations
import base64, json, os, re
from pathlib import Path

UA = {"User-Agent": "todays-korean-card-agent/1.0"}
# 무섭거나 위협적인 사진은 보는 사람이 피하게 되므로 검색어에서부터 뺀다
SCARY = re.compile(r"\b(blood|bloody|gore|wound|injur\w*|weapon|gun|knife|horror|scary|monster|corpse|dead|attack\w*|fight\w*|violen\w*|snarl\w*|growl\w*|teeth|fangs|snake|spider)\b", re.I)


def clean_query(q: str) -> str:
    return re.sub(r"\s+", " ", SCARY.sub("", q or "")).strip()


def pixabay(q: str, key: str, n: int = 4) -> list[dict]:
    """Pixabay 규칙: 같은 검색은 24시간 저장해 두고 쓰고, 쓸 사진은 주소를 걸지 않고 내려받는다(download)."""
    import requests, time
    f = Path(__file__).parent / "04_자료" / "사진검색_저장.json"
    cache = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    cache = {k: v for k, v in cache.items() if time.time() - v["t"] < 86400}
    if q not in cache:
        r = requests.get("https://pixabay.com/api/", headers=UA, timeout=20,
                         params={"key": key, "q": q[:100], "image_type": "photo", "safesearch": "true", "min_width": 1200, "min_height": 1000, "per_page": 12})
        if r.status_code != 200:
            raise RuntimeError(f"Pixabay HTTP {r.status_code}")  # 주소에 키가 들어 있으므로 주소는 남기지 않는다
        cache[q] = {"t": time.time(), "hits": r.json().get("hits", [])}
        f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    hits = [h for h in cache[q]["hits"] if not h.get("isAiGenerated")]  # 실제 사진만
    return [{"id": f"pixabay-{h['id']}", "url": h["largeImageURL"], "thumb": h["webformatURL"], "alt": h.get("tags", ""), "page": h["pageURL"],
             "credit": h.get("user", ""), "source": "Pixabay", "license": "Pixabay Content License(무료)", "query": q} for h in hits[:n]]


def openverse(q: str, n: int = 4) -> list[dict]:
    import requests
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, timeout=12,
                     params={"q": q, "license": "cc0", "category": "photograph", "source": "stocksnap,rawpixel", "page_size": n})
    if r.status_code != 200:
        raise RuntimeError(f"Openverse HTTP {r.status_code}")
    return [{"id": f"openverse-{p['id']}", "url": p["url"], "thumb": p["url"], "alt": p.get("title", ""), "page": p.get("foreign_landing_url", ""),
             "credit": p.get("creator") or "", "source": p.get("source", ""), "license": "CC0", "query": q}
            for p in (r.json().get("results") or []) if min(p.get("width") or 0, p.get("height") or 0) >= 900 and "png" not in (p.get("title") or "").lower()]


JUDGE = """역할: 당신은 20~30대가 보는 인스타그램 포스터의 사진 담당자입니다.
표현: {expr} – {meaning}
첫 장 문구: {hook}
사진 {n}장을 순서대로(0번부터) 봅니다. 문구와 같이 봤을 때 웃기거나 공감되어 멈춰 보게 되는 순서로 최대 3장을 골라 주세요.
지킬 규칙:
- 무섭거나 위협적인 사진(드러낸 이빨, 공격하거나 정면으로 노려보는 맹수·맹금류, 검은 바탕의 빛나는 눈, 피·상처·무기), 우울하거나 고통스러워 보이는 사진, 선정적인 사진, 어린이 사진(초상권), 상표·글자가 크게 보이는 사진, 유명인은 고르지 않는다.
- 사진 위쪽 1/4과 아래쪽 1/3에는 큰 글자가 올라간다. 얼굴이 화면을 꽉 채운 확대 사진은 글자가 눈·입을 가리므로 고르지 말고, 얼굴이 사진 높이의 절반 이하이고 주변에 여백이 있는 사진을 먼저 고른다.
- 문구의 "Me" 자리에 들어갈 표정이어야 한다. 표정이 문구와 반대인 사진(망한 상황인데 웃는 얼굴)과 얼굴이 없는 물건 사진은 고르지 않는다. 맞는 사진이 적으면 1~2장만 골라도 된다.
- 귀엽기만 한 사진보다 표정이나 상황이 분명한 사진을 고른다.
- focus 는 얼굴(없으면 주인공)의 가운데 위치이고 왼쪽 위가 [0,0], 오른쪽 아래가 [1,1]이다.
나가는 것의 형식: JSON 배열. 원소는 {{"index": 번호, "focus": [x, y], "reason": "한 문장(한국어)"}}."""


def judge(cands: list[dict], expr: str, meaning: str, hook: str, key: str) -> list[dict]:
    """Gemini 가 사진을 직접 보고 고른다. 실패하면 찾은 순서대로 쓴다."""
    import requests
    from run_pipeline import GEMINI_MODELS
    parts, used = [], []
    for c in cands[:8]:
        try:
            b = fetch(c["thumb"], 2)
        except Exception:
            continue
        used.append(c); parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}})
    parts.append({"text": JUDGE.format(expr=expr, meaning=meaning, hook=hook, n=len(used))})
    for model in GEMINI_MODELS:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": key}, timeout=60,
                              json={"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            if r.status_code != 200:
                continue
            got = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            out = []
            for g in got[:3]:
                x, y = (min(max(float(v), 0), 1) for v in g["focus"])
                out.append({**used[int(g["index"])], "focus": [x, y], "reason": g.get("reason", "")})
            return out
        except Exception:
            continue
    return [{**c, "focus": [0.5, 0.4], "reason": "AI가 사진을 보지 못해 검색 순서대로 보여 준다"} for c in used[:3]]


def candidates(queries: list[str], expr: str, meaning: str, hook: str, gemini_key: str) -> tuple[list[dict], str]:
    """사진 후보 최대 3장과 수집 기록."""
    key, found, seen, log = os.environ.get("PIXABAY_API_KEY", ""), [], set(), []
    for q in [x for x in map(clean_query, queries) if x][:3]:
        try:
            got = pixabay(q, key) if key else openverse(q)
        except Exception as e:
            log.append(str(e)[:60] or type(e).__name__); continue
        for c in got:
            if c["id"] not in seen:
                seen.add(c["id"]); found.append(c)
    if not found:
        return [], "사진을 찾지 못함: " + ("; ".join(dict.fromkeys(log)) or "검색 결과 없음") + ("" if key else " (PIXABAY_API_KEY 가 없음)")
    return judge(found, expr, meaning, hook, gemini_key), f"{'Pixabay' if key else 'Openverse CC0'} 사진 {len(found)}장에서 고름"


def save_photo(data: bytes, path: Path) -> None:
    """휴대폰 사진의 회전 정보를 바로잡고, 위치 정보 같은 EXIF 를 지운 JPG 로 저장한다."""
    import io
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    im.thumbnail((2400, 2400)); im.save(path, quality=92)


def fetch(url: str, tries: int = 4) -> bytes:
    """한꺼번에 많이 받으면 잠깐 막히므로(429) 기다렸다가 다시 받는다."""
    import requests, time
    for i in range(tries):
        r = requests.get(url, headers=UA, timeout=40)
        if r.status_code != 429 or i == tries - 1:
            break
        time.sleep(4 * (i + 1))
    r.raise_for_status()
    return r.content


def download(c: dict, path: Path) -> None:
    try:
        data = fetch(c["url"])
    except Exception:  # 큰 사진이 끝내 안 되면 작은 사진으로라도 만든다
        data = fetch(c["thumb"], 2)
    save_photo(data, path)
