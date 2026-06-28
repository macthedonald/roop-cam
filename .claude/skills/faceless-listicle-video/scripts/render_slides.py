#!/usr/bin/env python3
"""Render one PNG slide per beat from an episode.json, matching the faceless
listicle slideshow style (pillarboxed 4:3 slide, Comic Sans title, corner icon,
centered media, punchy bottom caption).

Usage:
    python3 render_slides.py episodes/<slug>/episode.json

Output:
    episodes/<slug>/slides/slide_000.png, slide_001.png, ...

For VIDEO media beats the slide is rendered WITHOUT the center media (transparent
hole); the clip is overlaid into the center box at assembly time.
Center media box: x=480 y=160 w=960 h=720 (inside the 1920x1080 frame).
"""
import base64
import json
import mimetypes
import os
import sys

W, H = 1920, 1080
BOX = {"x": 480, "y": 160, "w": 960, "h": 720}  # center media region
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi"}


def data_uri(path):
    """Inline a local asset as a data URI so the HTML is self-contained."""
    if not path or not os.path.exists(path):
        return None
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def is_video(path):
    return os.path.splitext(path or "")[1].lower() in VIDEO_EXTS


def caption_css(style):
    if style == "yellow-outline":
        return (
            "color:#ffd400;font-weight:800;"
            "-webkit-text-stroke:3px #000;paint-order:stroke fill;"
            "font-size:84px;letter-spacing:1px;"
        )
    # bold-black (default)
    return "color:#111;font-weight:700;font-size:72px;font-family:Arial,Helvetica,sans-serif;"


def build_html(item, beat, theme, base_dir):
    icon = data_uri(os.path.join(base_dir, item.get("icon", "")))
    media = beat.get("media", []) or []
    # Resolve media that are IMAGES (videos are left as a hole for overlay).
    img_uris = []
    for m in media:
        full = os.path.join(base_dir, m)
        if is_video(m):
            img_uris.append(None)  # placeholder hole
        else:
            img_uris.append(data_uri(full))

    n = max(1, len(media))
    # Two images -> side by side; one -> centered; else stack/center.
    media_html = ""
    gap = 40
    if n == 2:
        cw = (BOX["w"] - gap) // 2
        cells = []
        for u in img_uris:
            if u:
                cells.append(
                    f'<div class="cell" style="width:{cw}px;height:{BOX["h"]}px">'
                    f'<img src="{u}"/></div>'
                )
            else:
                cells.append(
                    f'<div class="cell hole" style="width:{cw}px;height:{BOX["h"]}px"></div>'
                )
        media_html = (
            f'<div class="media-row" style="gap:{gap}px">' + "".join(cells) + "</div>"
        )
    else:
        u = img_uris[0] if img_uris else None
        if u:
            media_html = (
                f'<div class="cell" style="width:{BOX["w"]}px;height:{BOX["h"]}px">'
                f'<img src="{u}"/></div>'
            )
        else:
            media_html = (
                f'<div class="cell hole" style="width:{BOX["w"]}px;height:{BOX["h"]}px"></div>'
            )

    icon_html = f'<img class="icon" src="{icon}"/>' if icon else ""
    caption = beat.get("caption", "")
    cstyle = caption_css(beat.get("captionStyle", theme.get("defaultCaptionStyle", "bold-black")))
    caption_html = (
        f'<div class="caption" style="{cstyle}">{caption}</div>' if caption else ""
    )

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
html,body {{ width:{W}px; height:{H}px; overflow:hidden; }}
.frame {{ position:relative; width:{W}px; height:{H}px;
         background:{theme.get('barColor','#000')}; }}
.slide {{ position:absolute; left:{BOX['x']}px; top:0; width:{W - 2*BOX['x']}px;
          height:{H}px; background:{theme.get('background','#fff')}; }}
.title {{ position:absolute; top:24px; left:0; width:100%; text-align:center;
          font-family:{theme.get('font')}; color:{theme.get('titleColor','#111')};
          font-size:64px; font-weight:700; }}
.icon {{ position:absolute; top:24px; left:24px; width:170px; height:110px;
         object-fit:contain; }}
.media-wrap {{ position:absolute; left:{BOX['x']}px; top:{BOX['y']}px;
              width:{BOX['w']}px; height:{BOX['h']}px;
              display:flex; align-items:center; justify-content:center; }}
.media-row {{ display:flex; align-items:center; justify-content:center;
             width:100%; height:100%; }}
.cell {{ display:flex; align-items:center; justify-content:center; }}
.cell img {{ max-width:100%; max-height:100%; object-fit:contain; }}
.hole {{ background:#00ff00; }}  /* chroma hole for video overlay reference */
.caption {{ position:absolute; bottom:40px; left:0; width:100%; text-align:center;
            font-family:{theme.get('font')}; }}
</style></head><body>
<div class="frame">
  <div class="slide">
    <div class="title">{item.get('name','')}</div>
    {icon_html}
  </div>
  <div class="media-wrap">{media_html}</div>
  {caption_html}
</div></body></html>"""


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: render_slides.py episodes/<slug>/episode.json")
    ep_path = sys.argv[1]
    base_dir = os.path.dirname(os.path.abspath(ep_path))
    with open(ep_path) as f:
        ep = json.load(f)
    theme = ep.get("theme", {})
    out_dir = os.path.join(base_dir, "slides")
    os.makedirs(out_dir, exist_ok=True)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("playwright not installed: pip3 install playwright")

    exe = os.environ.get("CHROMIUM_PATH", "/opt/pw-browsers/chromium")
    launch_kwargs = {"args": ["--no-sandbox", "--disable-setuid-sandbox", "--force-color-profile=srgb"]}
    if os.path.exists(exe):
        launch_kwargs["executable_path"] = exe

    idx = 0
    manifest = []
    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": W, "height": H},
                                device_scale_factor=1)
        for item in ep.get("items", []):
            for beat in item.get("beats", []):
                html = build_html(item, beat, theme, base_dir)
                page.set_content(html, wait_until="networkidle")
                out = os.path.join(out_dir, f"slide_{idx:03d}.png")
                page.screenshot(path=out, clip={"x": 0, "y": 0, "width": W, "height": H})
                has_video = any(is_video(m) for m in (beat.get("media") or []))
                manifest.append({"index": idx, "slide": out,
                                 "media": beat.get("media", []),
                                 "has_video": has_video})
                print(f"rendered slide_{idx:03d}.png  (video={has_video})")
                idx += 1
        browser.close()

    with open(os.path.join(base_dir, "slides_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n{idx} slides -> {out_dir}")


if __name__ == "__main__":
    main()
