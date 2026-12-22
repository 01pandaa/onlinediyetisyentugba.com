#!/usr/bin/env python3
"""Diyetisyen Tuğba Şeker Ağaç sosyal medya görsel/video üretici.

Kullanım:
  python3 uret.py kaydirmali spec.json cikti_klasoru   -> 1080x1350 JPG sayfalar (01.jpg, 02.jpg, ...)
  python3 uret.py video      spec.json cikti_klasoru   -> 1080x1920 video.mp4 + kapak.jpg

spec.json:
{
  "kicker": "Beslenme rehberi",
  "title": "Dengeli tabak nasıl kurulur?",
  "subtitle": "Kalori saymadan, 4 adımda",          (isteğe bağlı)
  "points": [
    {"title": "...", "body": "..."},                 (body ve/veya items)
    {"title": "Malzemeler", "items": ["...", "..."], "label": "•"}   (label: sayı yerine gösterilecek kısa işaret, isteğe bağlı)
  ],
  "closing": {"title": "...", "cta": "..."}
}
Kaydırmalı gönderide 3-6 madde; videoda 3-5 madde ve kısa metin kullanın.
Metin taşarsa betik UYARI yazar ve 2 koduyla çıkar; metni kısaltıp yeniden çalıştırın.
"""
import base64
import html
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
HANDLE = "@dyt.tugbasekeragac"
NOTE = "Genel bilgilendirme amaçlıdır; kişiye özel beslenme planının yerini tutmaz."
SLIDE_SECONDS = 4.0
FADE = 0.5


def data_uri(name: str) -> str:
    return "data:image/png;base64," + base64.b64encode((ASSETS / name).read_bytes()).decode()


def css(video: bool) -> str:
    h = 1920 if video else 1350
    pad_top = 250 if video else 96
    foot = 400 if video else 72
    return f"""
*{{box-sizing:border-box;margin:0;padding:0}}
h1,h2{{text-wrap:balance}}
html,body{{width:1080px;height:{h}px}}
body{{font-family:Inter,'Segoe UI',Arial,sans-serif;-webkit-font-smoothing:antialiased}}
.slide{{width:1080px;height:{h}px;position:relative;overflow:hidden;padding:{pad_top}px 88px 0}}
.serif{{font-family:Lora,Georgia,'Times New Roman',serif}}
.dark{{background:#164e33;color:#fffdf6}}
.light{{background:#fffdf6;color:#0f172a}}
.kicker{{font-size:28px;letter-spacing:.22em;text-transform:uppercase;font-weight:600;color:#eab308}}
.rule{{width:96px;height:6px;background:#eab308;border-radius:3px;margin:36px 0 44px}}
.cover .inner{{position:relative;margin-top:{160 if video else 150}px}}
.cover h1{{font-size:{112 if video else 104}px;line-height:1.08;font-weight:600;letter-spacing:-.01em}}
.cover .sub{{font-size:{46 if video else 42}px;line-height:1.35;margin-top:40px;color:#d5e3da}}
.cover .leaf{{position:absolute;right:-140px;top:-140px;width:520px;height:520px;border-radius:50%;
  background:radial-gradient(circle at 35% 35%,#1f6a46,#164e33 70%)}}
.foot{{position:absolute;left:88px;right:88px;bottom:{foot}px;display:flex;align-items:center;justify-content:space-between}}
.foot img.logo{{height:120px}}
.foot img.ikon{{height:72px}}
.swipe{{font-size:30px;font-weight:600;color:#eab308;letter-spacing:.04em}}
.handle{{font-size:28px;font-weight:600;color:#164e33;margin-left:20px}}
.left{{display:flex;align-items:center}}
.count{{font-size:28px;font-weight:600;color:#718078;letter-spacing:.08em}}
.point{{padding-top:{pad_top + 54}px}}
.num{{font-size:{280 if video else 260}px;line-height:.9;font-weight:600;color:#eab308}}
.point h2{{font-size:{88 if video else 80}px;line-height:1.12;font-weight:600;color:#164e33;margin-top:44px}}
.point p,.point li{{font-size:{54 if video else 48}px;line-height:1.45;color:#475569}}
.point p{{margin-top:40px}}
.point ul{{list-style:none;margin-top:36px}}
.point li{{padding-left:44px;position:relative;margin-top:14px;font-size:{48 if video else 42}px}}
.point li::before{{content:'';position:absolute;left:0;top:.62em;width:18px;height:18px;border-radius:50%;background:#eab308}}
.point .band{{position:absolute;left:0;top:0;bottom:0;width:22px;background:#164e33}}
.closing .inner{{margin-top:{180 if video else 120}px}}
.closing h2{{font-size:{84 if video else 76}px;line-height:1.18;font-weight:600}}
.closing .cta{{display:inline-block;margin-top:56px;padding:26px 40px;border-radius:999px;background:#eab308;
  color:#0f172a;font-size:36px;font-weight:700}}
.closing .note{{position:absolute;left:88px;right:88px;bottom:{foot + 160}px;font-size:26px;line-height:1.45;color:#d5e3da}}
"""


def page(body: str, cls: str, video: bool) -> str:
    return (
        f"<!doctype html><html lang='tr'><head><meta charset='utf-8'><style>{css(video)}</style></head>"
        f"<body><div class='slide {cls}'>{body}</div></body></html>"
    )


def build(spec: dict, video: bool) -> list[str]:
    e = html.escape
    logo_light = data_uri("tugba-logo-yatay-light.png")
    ikon = data_uri("tugba-logo-ikon.png")
    points = spec["points"]
    total = len(points) + 2
    pages = []
    first_cue = "" if video else "<div class='swipe'>Kaydır →</div>"

    pages.append(page(
        "<div class='leaf'></div>"
        f"<div class='inner'><div class='kicker'>{e(spec['kicker'])}</div><div class='rule'></div>"
        f"<h1 class='serif'>{e(spec['title'])}</h1>"
        + (f"<div class='sub'>{e(spec['subtitle'])}</div>" if spec.get("subtitle") else "")
        + "</div>"
        f"<div class='foot'><img class='logo' src='{logo_light}'>{first_cue}</div>",
        "dark cover", video,
    ))

    n = 0
    for i, p in enumerate(points, start=1):
        if p.get("label"):
            mark = e(p["label"])
        else:
            n += 1
            mark = str(n)
        body = f"<p>{e(p['body'])}</p>" if p.get("body") else ""
        if p.get("items"):
            body += "<ul>" + "".join(f"<li>{e(x)}</li>" for x in p["items"]) + "</ul>"
        counter = "" if video else f"<div class='count'>{i + 1} / {total}</div>"
        pages.append(page(
            "<div class='band'></div>"
            f"<div class='num serif'>{mark}</div>"
            f"<h2 class='serif'>{e(p['title'])}</h2>{body}"
            f"<div class='foot'><div class='left'><img class='ikon' src='{ikon}'>"
            f"<span class='handle'>{HANDLE}</span></div>{counter}</div>",
            "light point", video,
        ))

    c = spec["closing"]
    pages.append(page(
        "<div class='inner'><div class='kicker'>Özetle</div><div class='rule'></div>"
        f"<h2 class='serif'>{e(c['title'])}</h2>"
        f"<div class='cta'>{e(c['cta'])}</div></div>"
        f"<div class='note'>{NOTE}</div>"
        f"<div class='foot'><img class='logo' src='{logo_light}'>"
        f"<div class='swipe'>{HANDLE}</div></div>",
        "dark closing", video,
    ))
    return pages


def shoot(pages: list[str], out: Path, video: bool) -> tuple[list[Path], bool]:
    h = 1920 if video else 1350
    files, bad = [], False
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        tab = browser.new_page(viewport={"width": 1080, "height": h})
        for n, doc in enumerate(pages, start=1):
            tab.set_content(doc, wait_until="load")
            tab.evaluate("document.fonts.ready")
            overflow = tab.evaluate(
                "(() => {const lim=(document.querySelector('.note')||document.querySelector('.foot')).getBoundingClientRect().top;"
                "let m=0;document.querySelectorAll('h1,h2,p,li,.sub,.cta').forEach(x=>{m=Math.max(m,x.getBoundingClientRect().bottom)});"
                "return m>lim-24})()"
            )
            if overflow:
                bad = True
                print(f"UYARI: {n}. sayfada metin taşıyor; metni kısaltın.")
            f = out / f"{n:02d}.jpg"
            tab.screenshot(path=str(f), type="jpeg", quality=93)
            files.append(f)
        browser.close()
    return files, bad


def make_video(files: list[Path], out: Path) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for f in files:
        cmd += ["-loop", "1", "-t", str(SLIDE_SECONDS), "-i", str(f)]
    total = len(files) * SLIDE_SECONDS - (len(files) - 1) * FADE
    cmd += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    parts, last = [], "[0:v]"
    for i in range(1, len(files)):
        offset = i * (SLIDE_SECONDS - FADE)
        lab = f"[v{i}]"
        parts.append(f"{last}[{i}:v]xfade=transition=slideleft:duration={FADE}:offset={offset}{lab}")
        last = lab
    parts.append(f"{last}format=yuv420p[out]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-map", f"{len(files)}:a",
            "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart", str(out / "video.mp4")]
    subprocess.run(cmd, check=True)


def main() -> None:
    mode, spec_path, out_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    video = mode == "video"
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    files, bad = shoot(build(spec, video), out_dir, video)
    if video:
        make_video(files, out_dir)
        files[0].rename(out_dir / "kapak.jpg")
        for f in files[1:]:
            f.unlink()
        print(f"video.mp4 + kapak.jpg: {out_dir}")
    else:
        print(f"{len(files)} sayfa: {out_dir}")
    sys.exit(2 if bad else 0)


if __name__ == "__main__":
    main()
