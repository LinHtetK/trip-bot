"""PDF and JPG share one HTML template; Chromium does the Myanmar text shaping."""
import base64
from html import escape
from pathlib import Path

from playwright.async_api import async_playwright

from .i18n import cat, money, t


def _font_face(font_dir: str, weight: str, name: str) -> str:
    path = Path(font_dir) / name
    if not path.is_file():
        raise FileNotFoundError(f"Myanmar font missing: {path} (set FONT_DIR)")
    data = base64.b64encode(path.read_bytes()).decode()
    return (f"@font-face{{font-family:MM;font-weight:{weight};"
            f"src:url(data:font/ttf;base64,{data})}}")


def build_html(trip_name: str, rep: dict, lang: str, font_dir: str) -> str:
    e, x = escape, rep["totals"]
    cats = "".join(f"<tr><td>{e(cat(r['category'], lang))}</td><td class=n>{r['total']:,}</td></tr>"
                   for r in rep["by_category"])
    rows = "".join(f"<tr><td class=d>{r['at']}</td><td>{e(cat(r['category'], lang))}<br>"
                   f"<small>{e(r['note'])}</small></td><td class=n>{r['amount_mmk']:,}</td></tr>"
                   for r in rep["entries"])
    pending = f"<p class=warn>{e(t('pending', lang, n=rep['pending']))}</p>" if rep["pending"] else ""
    net_key = "net" if x["net"] >= 0 else "loss"
    return f"""<!doctype html><meta charset=utf-8><style>
{_font_face(font_dir, 'normal', 'NotoSansMyanmar-Regular.ttf')}
{_font_face(font_dir, 'bold', 'NotoSansMyanmar-Bold.ttf')}
body{{font-family:MM,sans-serif;margin:0;padding:28px;background:#fff;color:#111;font-size:14px;line-height:1.8}}
h1{{font-size:22px;margin:0 0 12px}} table{{width:100%;border-collapse:collapse;margin-bottom:20px}}
td,th{{border-bottom:1px solid #ddd;padding:5px 4px;text-align:left;vertical-align:top;overflow-wrap:anywhere}}
.n{{text-align:right;white-space:nowrap}} .d{{white-space:nowrap}} tr{{break-inside:avoid}}
.net{{font-size:20px;font-weight:bold;color:{'#0a6b2d' if x['net'] >= 0 else '#b00020'}}} .warn{{color:#a15c00}}
</style><h1>{e(trip_name)}</h1>
<div>{e(t('revenue', lang))}: <b>{money(x['revenue'], lang)}</b></div>
<div>{e(t('expense', lang))}: <b>{money(x['expense'], lang)}</b></div>
<div class=net>{e(t(net_key, lang))}: {money(abs(x['net']), lang)}</div>{pending}
<table><tr><th>{e(t('category', lang))}</th><th class=n>{e(t('amount', lang))}</th></tr>{cats}</table>
<table><tr><th>{e(t('date', lang))}</th><th>{e(t('note', lang))}</th><th class=n>{e(t('amount', lang))}</th></tr>{rows}</table>"""


async def render_file(html: str, fmt: str) -> bytes:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page(viewport={"width": 640, "height": 400},
                                          device_scale_factor=2, java_script_enabled=False)
            await page.set_content(html, wait_until="load")
            await page.evaluate("document.fonts.ready.then(() => true)")
            if fmt == "pdf":
                return await page.pdf(format="A4", print_background=True)
            return await page.screenshot(type="jpeg", quality=90, full_page=True)
        finally:
            await browser.close()
