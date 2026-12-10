"""Convierte el registro de ejecución (JSON) en imágenes de evidencia, una por caso.
Uso: python generar_evidencias.py resultados.json carpeta_capturas carpeta_salida "Ejecución inicial (10-12-2026)"
"""
import asyncio, base64, html, json, os, sys
from playwright.async_api import async_playwright

RES, CAPS, OUT, ROTULO = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
datos = json.load(open(RES))

CSS = """
body{margin:0;background:#fff;font-family:'DejaVu Sans Mono',Consolas,monospace;font-size:13px;color:#1e1e1e}
.caja{width:920px;border:1px solid #9aa5b1;border-radius:6px;overflow:hidden}
.cab{background:#0b3a5b;color:#fff;padding:8px 12px;font-family:Helvetica,Arial,sans-serif;display:flex;justify-content:space-between}
.cab b{font-size:15px}.cab span{font-size:12px;opacity:.85}
.cuerpo{background:#f7f9fb;padding:10px 12px}
.paso{margin:0 0 9px 0;padding-bottom:7px;border-bottom:1px dashed #d0d7de}
.et{font-family:Helvetica,Arial,sans-serif;font-weight:bold;color:#0b3a5b;margin-bottom:3px}
.req{color:#6a1b9a}.ok{color:#1b7a3d;font-weight:bold}.err{color:#b3261e;font-weight:bold}.warn{color:#9a6700;font-weight:bold}
.txt{white-space:pre-wrap;word-break:break-all}
.nota{font-family:Helvetica,Arial,sans-serif;color:#444;margin:4px 0}
.res{font-family:Helvetica,Arial,sans-serif;padding:8px 12px;border-top:1px solid #9aa5b1}
.aprobada{background:#e8f6ef}.rechazada{background:#fdecea}
.imgs{display:flex;gap:8px;margin-top:6px}.imgs img{width:444px;border:1px solid #ccc}
.serie{display:grid;grid-template-columns:1fr 1fr 1fr;gap:2px 10px;margin:0 0 9px 0;padding-bottom:7px;border-bottom:1px dashed #d0d7de;font-size:12px}
"""


def color(codigo):
    return "ok" if codigo < 300 else ("warn" if codigo < 500 and codigo in (400, 401, 403, 404, 405, 409, 429) else "err")


def tarjeta(c):
    h = [f'<div class="caja"><div class="cab"><b>{c["cid"]} · {html.escape(c["titulo"])}</b><span>{html.escape(ROTULO)}</span></div><div class="cuerpo">']
    serie = []

    def volcar():
        if serie:
            h.append('<div class="serie">' + "".join(f'<div>{html.escape(x["etiqueta"])} <span class="{color(x["estado"])}">{x["estado"]}</span></div>' for x in serie) + "</div>")
            serie.clear()

    for p in c["pasos"]:
        if "metodo" in p and "→" in p["etiqueta"] and len(c["pasos"]) > 8:
            serie.append(p)
            continue
        volcar()
        h.append('<div class="paso">')
        h.append(f'<div class="et">{html.escape(p["etiqueta"])}</div>')
        if "metodo" in p:
            h.append(f'<div class="txt"><span class="req">{p["metodo"]} {html.escape(p["ruta"])}</span>  (usuario: {html.escape(str(p["usuario"]))})</div>')
            if p.get("cuerpo"):
                h.append(f'<div class="txt">{html.escape(json.dumps(p["cuerpo"], ensure_ascii=False))}</div>')
            h.append(f'<div class="txt">← <span class="{color(p["estado"])}">HTTP {p["estado"]}</span> {html.escape(p["respuesta"])}</div>')
        else:
            h.append(f'<div class="txt">{html.escape(p["detalle"])}</div>')
        h.append("</div>")
    volcar()
    for n in c.get("notas", []):
        h.append(f'<div class="nota">• {html.escape(n)}</div>')
    imgs = []
    for cap in c.get("capturas", [])[:2]:
        ruta = os.path.join(CAPS, cap)
        if os.path.exists(ruta):
            b64 = base64.b64encode(open(ruta, "rb").read()).decode()
            imgs.append(f'<img src="data:image/png;base64,{b64}">')
    if imgs:
        h.append('<div class="imgs">' + "".join(imgs) + "</div>")
    clase = "aprobada" if c["estado"] == "Aprobada" else "rechazada"
    h.append(f'</div><div class="res {clase}"><b>Resultado obtenido:</b> {html.escape(c["obtenido"])}<br><b>Estado:</b> {c["estado"]}</div></div>')
    return "".join(h)


async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        pg = await nav.new_page(viewport={"width": 960, "height": 800}, device_scale_factor=2)
        for c in datos["casos"]:
            await pg.set_content(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{tarjeta(c)}</body></html>")
            await pg.wait_for_timeout(150)
            await pg.locator(".caja").screenshot(path=os.path.join(OUT, f"{c['cid']}.png"))
        await nav.close()
    print("Evidencias en", OUT)

asyncio.run(main())
