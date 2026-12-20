"""카드 문구(04_카드문구.json)와 사진으로 포스터 PNG 7장을 만든다.

사용법
  python3 render_cards.py 04_자료/run_<시각>              # 사진 후보 1번으로
  python3 render_cards.py 04_자료/run_<시각> --photo 2    # 사진 후보 2번으로(0 이면 사진 없이)
  python3 render_cards.py 04_자료/run_<시각> --file 내사진.jpg

디자인 방향(2026-12, 교수님 피드백): 귀여운 파스텔이 아니라 20~30대가 멈춰 보는 직설적인 포스터.
  1 밈 문구 + 실제 사진 + 아주 큰 표현  2 뜻  3 채팅  4 유래(근거가 없으면 느낌)  5 예문  6 한마디 경고·팁  7 태그·저장 권유
틀은 코드가 고정하고(품질이 매번 같게), 강조색은 번호마다 돌아가며 바뀐다. AI 는 문구와 사진 후보만 맡는다.
고정 표시: 계정 배지, 「Today's Korean #번호」, 노란색(#FFD43B).

검사(코드): 7장인지, 글자가 칸·카드 밖으로 넘치는지, 너무 작아졌는지(34px 미만), 배지가 가려졌는지, 한글 폰트가 로드됐는지, 사진이 너무 어두운지.
"""
from __future__ import annotations
import argparse, html, json, sys
from pathlib import Path

ACCOUNT = "@ozoda_korean"
SERIES = "Today’s Korean"
YELLOW = "#FFD43B"
W, H = 1080, 1350
BASE = Path(__file__).parent
FONTS = ("https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=Archivo:wdth,wght@75..100,600..900&display=block",
         "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css")
# (이름, 2장 바탕, 채팅 바탕). 노란색과 확실히 다르고 검은 글자·흰 글자가 모두 읽히는 선명한 색
PALETTES = [("빨강", "#FF3D1F", "#B9CBD6"), ("파랑", "#3D7BFF", "#CFE0C8"), ("초록", "#12A150", "#E3CFDC"), ("분홍", "#FF4F93", "#C9D3E8")]

CSS = f"""
*{{box-sizing:border-box;margin:0}}
body{{background:#777;--y:{YELLOW};--k:#111}}
.card{{position:relative;width:{W}px;height:{H}px;overflow:hidden;margin-bottom:20px;background:#fff;color:var(--k);font-family:Archivo,Pretendard,'Noto Sans CJK KR',sans-serif}}
.ko{{font-family:'Black Han Sans',Pretendard,'Noto Sans CJK KR',sans-serif;font-weight:400;letter-spacing:-.02em;word-break:keep-all}}
.en{{font-family:Archivo,'Black Han Sans',Pretendard,sans-serif;font-stretch:80%;font-weight:900;letter-spacing:-.015em;word-spacing:.1em;line-height:1.04;word-break:keep-all}}
.p{{font:700 50px/1.32 Archivo,Pretendard,sans-serif}}
.sig{{position:absolute;top:48px;left:56px;right:56px;display:flex;justify-content:space-between;z-index:9;font:800 30px/1 Archivo,Pretendard,sans-serif}}
.sig span{{background:#111;color:#fff;padding:13px 18px}} .sig span+span{{background:var(--y);color:#111}} .ony .sig span+span{{background:#fff}}
.abs{{position:absolute;left:56px;right:56px}}
.hl{{background:var(--y);-webkit-box-decoration-break:clone;box-decoration-break:clone;padding:.02em .16em}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.55) 0,rgba(0,0,0,0) 34%,rgba(0,0,0,0) 68%,rgba(0,0,0,.45) 100%)}}
.expr{{text-align:center;color:var(--y);-webkit-text-stroke:.066em #111;paint-order:stroke fill;line-height:.94}}
.msg{{display:flex;gap:20px;align-items:flex-end;margin-bottom:36px}} .msg.me{{justify-content:flex-end}}
.bub{{background:#fff;padding:26px 34px;border-radius:8px 30px 30px 30px;max-width:800px;font:700 56px/1.3 Pretendard,sans-serif;word-break:keep-all}}
.bub small{{display:block;font:600 40px/1.3 Archivo,sans-serif;letter-spacing:0;color:#333;margin-top:6px}}
.me .bub{{background:var(--y);border-radius:30px 8px 30px 30px}}
"""

# 글자를 칸에 맞춰 줄인다: data-fit="최대px", data-h="칸 높이px"
FIT_JS = """() => document.querySelectorAll('[data-fit]').forEach(el => {
  let s = +el.dataset.fit; const h = +(el.dataset.h || 1e6); el.style.fontSize = s + 'px';
  while (s > 30 && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > h)) { s -= 2; el.style.fontSize = s + 'px'; } })"""

CHECK_JS = r"""() => {
  const out = [], cards = document.querySelectorAll('.card');
  if (cards.length !== 7) out.push(`카드 ${cards.length}장(7장 아님)`);
  cards.forEach((c, i) => { const n = i + 1; c.scrollIntoView({block: 'start'}); const cr = c.getBoundingClientRect();
    c.querySelectorAll('[data-slot]').forEach(el => { const r = el.getBoundingClientRect(), k = el.dataset.slot, fs = parseFloat(getComputedStyle(el).fontSize);
      if (r.width < 5 || r.height < 5) out.push(`${n}장 ${k} 글자가 보이지 않음`);
      if (r.left < cr.left - 1 || r.right > cr.right + 1 || r.top < cr.top - 1 || r.bottom > cr.bottom + 1 || el.scrollWidth > el.clientWidth + 2) out.push(`${n}장 ${k} 글자가 밖으로 넘침`);
      if (el.dataset.h && el.scrollHeight > +el.dataset.h + 2) out.push(`${n}장 ${k} 글자가 칸보다 김`);
      if (fs < 34) out.push(`${n}장 ${k} 글자 ${fs}px(34px 미만)`); });
    const flow = c.querySelector('[data-flow]'); if (flow && flow.getBoundingClientRect().bottom > cr.bottom - 40) out.push(`${n}장 내용이 아래로 넘침`);
    c.querySelectorAll('.sig span').forEach(s => { const r = s.getBoundingClientRect(), t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (!s.contains(t)) out.push(`${n}장 배지 가려짐`); }); });
  const ok = f => [...document.fonts].some(x => x.family.replace(/["']/g, '') === f && x.status === 'loaded');
  if (!ok('Black Han Sans')) out.push('한글 제목 폰트 로드 실패'); if (!ok('Archivo')) out.push('영어 폰트 로드 실패');
  return out; }"""


def esc(s) -> str:
    return html.escape(str(s or ""))


def next_series_no(uid: str = "owner") -> int:
    """#N = 이 사람이 이미 쓴(승인·예약한) 표현 개수 + 1. 디자인을 다시 만들어도 같은 번호."""
    import used_store
    return used_store.next_series_no(uid)


def photo_tag(src: Path, focus, bw: int, bh: int, at_y: float, zoom: float = 1.0) -> str:
    """얼굴(focus)이 칸의 가운데, 높이 at_y 자리에 오도록 사진을 놓는다. 사진 밖 빈 곳이 보이지 않게 끝에서 멈춘다."""
    from PIL import Image
    iw, ih = Image.open(src).size
    s = max(bw / iw, bh / ih) * zoom
    w, h = iw * s, ih * s
    left = min(0, max(bw - w, bw * 0.5 - focus[0] * w)); top = min(0, max(bh - h, bh * at_y - focus[1] * h))
    return (f'<div style="position:absolute;left:0;top:0;width:{bw}px;height:{bh}px;overflow:hidden"><img src="{src.resolve().as_uri()}" '
            f'style="position:absolute;left:{left:.0f}px;top:{top:.0f}px;width:{w:.0f}px;height:{h:.0f}px;filter:contrast(1.06) saturate(1.12)"></div>')


def build_html(card: dict, expr: str, no: int, account: str, pal: tuple, p1: tuple | None, p2: tuple | None, kind: str = "유행어") -> str:
    """p1(첫 장·마지막 장), p2(4장): (사진 경로, focus). 없으면 색 바탕으로 만든다."""
    P = card["poster"]; _, main, chat_bg = pal; roman = esc(card.get("romanization"))
    def t(text, cls, size, h, slot, style=""):
        return f'<div class="{cls}" data-slot="{slot}" data-fit="{size}" data-h="{h}" style="{style}">{text}</div>'
    br = "<br>".join
    out = []
    # 1 밈 문구 + 사진 + 표현
    bg = photo_tag(*p1, W, H, 0.45, 1.06) + '<div class="shade"></div>' if p1 else ""
    out.append(("", "#111" if p1 else main, bg
        + '<div class="abs" style="top:142px">' + t(br(map(esc, P["hook"])), "en", 100, 224, "밈 문구", "color:#fff") + "</div>"
        + f'<div class="abs" style="left:40px;right:40px;bottom:{104 if p1 else 300}px">' + t(esc(expr), "ko expr", 330, 400 if p1 else 640, "표현") + "</div>"
        + f'<div class="abs" style="bottom:42px;text-align:center;color:#fff;font:800 44px/1 Archivo,sans-serif" data-slot="로마자">{roman}</div>'))
    # 2 뜻
    parts = [x for x in P["meaning"].get("parts", []) if x][:2]
    top = (t(esc(parts[0]), "ko", 330, 340, "말뜻 1", "color:#fff;line-height:1") + t(f'<span class="en" style="font-size:.6em;vertical-align:.08em;margin-right:.14em">+</span>{esc(parts[1])}', "ko", 270, 300, "말뜻 2", "line-height:1.1;white-space:nowrap")
           if len(parts) == 2 else t(esc(expr), "ko", 360, 520, "표현", "color:#fff;line-height:1.02"))
    out.append(("", main, f'<div class="abs" data-flow style="top:168px">{top}<div style="height:12px;background:#111;margin:36px 0 42px"></div>'
        + t(f'{esc(P["meaning"]["line"][0])}<br><span style="color:#fff">{esc(P["meaning"]["line"][1])}</span>', "en", 112, 250, "뜻") + "</div>"
        + '<div class="abs" style="bottom:60px">' + t(esc(P["meaning"]["note"]), "p", 42, 170, "뜻 설명") + "</div>"))
    # 3 채팅
    msgs = ""
    for i, m in enumerate(P["chat"]):
        me = i == len(P["chat"]) - 1
        msgs += (f'<div class="msg me"><div class="bub ko" data-slot="채팅" data-fit="140" data-h="330" style="font-family:\'Black Han Sans\',Pretendard,sans-serif;font-weight:400;line-height:1.08;max-width:900px">{esc(m["ko"])}'
                 f'<small>{esc(m["en"])}</small></div></div>' if me else
                 f'<div class="msg"><div class="bub" data-slot="채팅">{esc(m["ko"])}<small>{esc(m["en"])}</small></div></div>')
    out.append(("", chat_bg, '<div class="abs" style="top:170px">' + t("When do<br>Koreans say it?", "en", 112, 250, "제목") + f'</div><div class="abs" data-flow style="top:456px">{msgs}</div>'))
    # 4 유래: 위는 사진 2, 아래는 어디서 왔는지. 유래 근거가 없으면 느낌 장
    v, o = P["vibe"], P.get("origin") or {}
    if o.get("line") and o.get("story"):
        ph = 560 if p2 else 0
        out.append(("", chat_bg, (photo_tag(*p2, W, ph, 0.5) if p2 else "") + f'<div class="abs" style="top:{ph + 50 if p2 else 190}px">'
            f'<span class="p" data-slot="유래 표시" style="background:#111;color:#fff;padding:8px 18px;font-size:42px">{"Why now?" if kind == "시기 단어" else "Where did it come from?"}</span><div style="height:30px"></div>'
            + t(f'{esc(o["line"][0])}<br><span class="hl">{esc(o["line"][1])}</span>', "en", 110 if p2 else 140, 270 if p2 else 420, "유래", "line-height:1.12")
            + '<div style="height:30px"></div>' + t(esc(o["story"]), "p", 46 if p2 else 60, 290 if p2 else 420, "유래 설명") + "</div>"))
    else:
        out.append(("", "#111" if p2 else chat_bg, (photo_tag(*p2, W, H, 0.42) if p2 else f'<div class="ko abs" style="top:330px;font-size:380px;line-height:1;color:#fff;text-align:center" aria-hidden="true">ㅋㅋㅋ</div>')
        + '<div class="abs" style="bottom:70px">' + t(f'<span class="hl">{esc(v[0])}</span><br><span class="hl" style="background:#fff">{esc(v[1])}</span>', "en", 128, 300, "느낌", "line-height:1.12") + "</div>"))
    # 5 예문
    ex = "".join((f'<div style="height:8px;background:#111;margin:48px 0 44px"></div>' if i else "") + t(mark(e["ko"], expr), "ko", 148, 340, "예문", "line-height:1.14")
                 + f'<div class="p" data-slot="예문 뜻" style="margin-top:22px">{esc(e["en"])}</div>' for i, e in enumerate(P["examples"]))
    out.append(("", "#fff", f'<div class="abs" data-flow style="top:186px"><div class="en" style="font-size:72px;color:{main};margin-bottom:30px">Say it like this</div>{ex}</div>'))
    # 6 한마디
    out.append(("ony", YELLOW, '<div class="abs" style="top:150px;left:44px;right:44px">' + t(esc(P["tip"]["big"]), "en", 540, 560, "한마디", "font-stretch:100%;letter-spacing:-.07em;line-height:.95;white-space:nowrap") + "</div>"
        + '<div class="abs" style="bottom:68px">' + t(esc(P["tip"]["line"]), "en", 116, 370, "팁") + '<div style="height:30px"></div>' + t(esc(P["tip"]["sub"]), "p", 48, 200, "팁 설명") + "</div>"))
    # 7 태그·저장
    last = (photo_tag(*p1, W, 820, 0.5) if p1 else f'<div class="ko abs" style="top:190px">{t(esc(expr), "ko", 330, 560, "표현", "color:#fff;line-height:1")}</div>')
    out.append(("", main, last + f'<div style="position:absolute;left:0;right:0;bottom:0;height:540px;background:{YELLOW};padding:54px 56px">'
        + t(esc(P["cta"]), "en", 104, 225, "마무리") + '<div class="p" style="margin:22px 0 30px" data-slot="저장 권유">Tag them. Save this for later.</div>'
        f'<span style="font:800 50px/1 Archivo,Pretendard,sans-serif;background:#111;color:#fff;display:inline-block;padding:18px 24px">{esc(account)}</span></div>'))
    sig = f'<div class="sig"><span>{esc(account)}</span><span>{esc(SERIES)} #{no}</span></div>'
    body = "".join(f'<section class="card {c}" style="background:{b}">{x}{sig}</section>' for c, b, x in out)
    links = "".join(f'<link rel="stylesheet" href="{html.escape(f)}">' for f in FONTS)
    return f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{links}<style>{CSS}</style></head><body>{body}</body></html>'


def mark(ko: str, expr: str) -> str:
    """예문에서 표현(활용형이면 같은 앞부분)을 노란 칸으로 강조한다."""
    i = ko.find(expr); n = len(expr)
    while i < 0 and n > 2:
        n -= 1; i = ko.find(expr[:n])
    if i < 0:
        return esc(ko)
    j = i + n
    while j < len(ko) and ("가" <= ko[j] <= "힣"):  # 활용 어미까지 같이 칠한다
        j += 1
    return f'{esc(ko[:i])}<span class="hl">{esc(ko[i:j])}</span>{esc(ko[j:])}'


DARK_MAX = 0.62   # 사진 장에서 어두운 픽셀이 이 비율을 넘으면 눈에 잘 안 띄므로 다른 사진을 고르게 한다
DARK_LEVEL = 60


def dark_ratio(png: Path) -> float:
    from PIL import Image
    px = Image.open(png).convert("RGB").resize((108, 135)).tobytes()
    return sum(1 for i in range(0, len(px), 3) if max(px[i:i + 3]) < DARK_LEVEL) / (len(px) // 3)


def render(page_html: str, out_dir: Path) -> list[str]:
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    page = out_dir / "cards.html"; page.write_text(page_html, encoding="utf-8")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")  # 내 컴퓨터: 설치된 Chrome
        except Exception:
            sys_chromium = next((x for x in ("/usr/bin/chromium", "/usr/bin/chromium-browser") if Path(x).exists()), None)
            # 배포 서버(Streamlit Cloud): packages.txt 로 설치한 시스템 Chromium, 없으면 playwright 기본 Chromium
            b = p.chromium.launch(executable_path=sys_chromium, args=["--no-sandbox"]) if sys_chromium else p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        pg.goto(page.resolve().as_uri(), wait_until="networkidle")
        pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(800)
        pg.evaluate(FIT_JS)
        problems = pg.evaluate(CHECK_JS)
        for i, el in enumerate(pg.query_selector_all(".card"), 1):
            el.screenshot(path=str(out_dir / f"card-{i}.png"))
        b.close()
    return problems


def make_cards(run_dir: Path, uid: str = "owner", photo: dict | None = None, photo2: dict | None = None) -> dict:
    """photo·photo2: {"path" 또는 "url", "focus", ...}. 없으면 사진 없는 포스터를 만든다."""
    import photos, used_store
    data = json.loads((run_dir / "04_카드문구.json").read_text(encoding="utf-8"))
    card, expr = data["card"], data["expression"]
    if "poster" not in card:
        raise RuntimeError("예전 형식의 카드 문구입니다. 「카드 문구 만들기」부터 다시 해 주세요.")
    no = next_series_no(uid); account = used_store.handle(uid) or ACCOUNT
    pal = PALETTES[(no - 1) % len(PALETTES)]
    problems, placed, used = [], [None, None], []
    for k, ph in enumerate((photo, photo2)):
        if not ph:
            continue
        try:
            path = Path(ph["path"]) if ph.get("path") else run_dir / f"photo-{k + 1}.jpg"
            if not ph.get("path"):
                photos.download(ph, path)
            placed[k] = (path, ph.get("focus") or [0.5, 0.4]); used.append({k2: v for k2, v in ph.items() if k2 != "thumb"})
        except Exception as e:
            problems.append(f"사진 {k + 1} 받기 실패({type(e).__name__}) → 사진 없이 만듦")
    problems += render(build_html(card, expr, no, account, pal, *placed, data.get("kind", "유행어")), run_dir / "cards")
    for n, ph in ((1, placed[0]), (4, placed[1])):
        if ph and (r := dark_ratio(run_dir / "cards" / f"card-{n}.png")) > DARK_MAX:
            problems.append(f"{n}장 사진이 너무 어두움({r * 100:.0f}%) → 다른 사진 추천")
    result = {"series_no": no, "account": account, "theme": f"{pal[0]} 포스터" + ("" if placed[0] else " · 사진 없음"), "photos": used, "problems": problems,
              "status": "검사 통과" if not problems else "확인 필요", "files": [f"cards/card-{i}.png" for i in range(1, 8)]}
    (run_dir / "05_카드디자인.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir"); ap.add_argument("--photo", type=int, default=1); ap.add_argument("--file"); ap.add_argument("--user", default="owner")
    a = ap.parse_args()
    run_dir = Path(a.run_dir) if Path(a.run_dir).is_absolute() else BASE / a.run_dir
    f = run_dir / "05_사진후보.json"
    c = json.loads(f.read_text(encoding="utf-8"))["photos"] if f.exists() else []
    first = {"path": a.file, "focus": [0.5, 0.4], "source": "내 사진"} if a.file else (c[a.photo - 1] if 0 < a.photo <= len(c) else None)
    r = make_cards(run_dir, a.user, first, next((x for x in c if x is not first), None))
    print(f"[{r['status']}] {SERIES} #{r['series_no']} – {r['theme']}: {r['problems'] or '문제 없음'}"); print("저장:", run_dir / "cards")
    return 0


if __name__ == "__main__":
    sys.exit(main())
