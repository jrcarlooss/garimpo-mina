#!/usr/bin/env python3
"""Gera páginas locais /oferta/ID/ (destino dos pins). NÃO publica.

Uso: gerar_paginas_oferta.py --ids id1,id2 [--saida DIR]
     gerar_paginas_oferta.py --todos --saida DIR   (só com OK do Carlos)
Produto fora do catálogo gera página "oferta encerrada" com link para o
catálogo (nunca 404). Sem Product/Offer com preço no schema: preço muda.
"""
import argparse, html, json, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent.parent
SITE = "https://minadogarimpo.com.br"
e = html.escape


def pagina(pid, p, hoje):
    if p is None:
        titulo = "Oferta encerrada | Mina do Garimpo"
        corpo = f"""<h1>Oferta encerrada</h1>
<p>Esta oferta não está mais no catálogo. Os achados mudam todos os dias:
veja as ofertas atuais no <a href="/catalogo/">catálogo completo</a> ou
desenterre os tesouros de hoje no <a href="/">jogo Mina do Garimpo</a>.</p>
<p>Preços podem mudar. Confira na loja antes de comprar.</p>"""
        desc = "Esta oferta foi encerrada. Veja os achados atuais no catálogo da Mina do Garimpo."
        og_img = f"{SITE}/preview.png"
    else:
        d = round((1 - p["price"] / p["old"]) * 100) if p.get("old") and p["old"] > p["price"] else 0
        titulo = f"{p['name']} | Garimpo de Ofertas"[:90]
        desc = (f"{p['name']} na {p['store']}. Link de afiliado. "
                "Preços podem mudar. Confira na loja.")[:155]
        og_img = p["img"] if str(p.get("img", "")).startswith("http") else f"{SITE}/preview.png"
        nota = f"<p>{e(p['note'])}</p>" if p.get("note") else ""
        preco = f"R$ {p['price']:.2f}".replace(".", ",")
        desconto_txt = f" Cerca de {d}% de desconto em {hoje:%d/%m/%Y}." if d else ""
        foto = (f'<img src="{e(p["img"])}" alt="{e(p["name"])}" '
                'loading="lazy" style="max-width:100%;border-radius:14px;background:#fff">'
                if str(p.get("img", "")).startswith("http") else "")
        corpo = f"""<h1>{e(p['name'])}</h1>
{foto}
<p>Achado garimpado na loja {e(p['store'])}.{desconto_txt}
Preço visto em {hoje:%d/%m/%Y}: {preco}. Preços podem mudar.
Confira na loja antes de comprar.</p>
{nota}
<p><a class="cta" href="{e(p['url'])}" target="_blank"
rel="sponsored nofollow noopener">Ver oferta na {e(p['store'])}</a></p>
<p>Link de afiliado: se você comprar por ele, a loja pode pagar uma
comissão ao Garimpo de Ofertas, sem custo extra para você. A compra, o
pagamento, a entrega e a troca acontecem direto na loja.</p>
<p>Quer mais achados? Veja o <a href="/catalogo/">catálogo completo</a>
ou jogue a <a href="/">Mina do Garimpo</a>.</p>"""
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}/oferta/{e(pid)}/">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}/oferta/{e(pid)}/">
<meta property="og:image" content="{e(og_img)}">
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"WebPage","name":{json.dumps(titulo, ensure_ascii=False)},"url":"{SITE}/oferta/{pid}/","inLanguage":"pt-BR"}}
</script>
<style>
body{{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#0b0714;color:#f3efff;margin:0}}
main{{max-width:680px;margin:0 auto;padding:28px 18px 40px;line-height:1.6;font-size:16px}}
h1{{font-size:26px;line-height:1.2}} a{{color:#ffb37a}}
.cta{{display:inline-block;background:#A855F7;color:#fff;font-weight:700;
padding:14px 28px;border-radius:999px;text-decoration:none}}
footer{{max-width:680px;margin:0 auto;padding:0 18px 34px;color:#b3a8d4;font-size:13px}}
</style>
</head>
<body>
<main>
{corpo}
</main>
<footer>Links de afiliado. Preços podem mudar. Confira na loja antes de comprar.</footer>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--saida", default=str(BASE / "pinterest" / "oferta-exemplos"))
    args = ap.parse_args()
    produtos = json.loads((BASE / "products.json").read_text(encoding="utf-8"))
    if isinstance(produtos, dict):
        produtos = produtos.get("products", [])
    por_id = {p["id"]: p for p in produtos if not p.get("lendario")}
    ids = list(por_id) if args.todos else [i.strip() for i in args.ids.split(",") if i.strip()]
    if not ids:
        print("Informe --ids ou --todos.", file=sys.stderr); return 1
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    saida = Path(args.saida)
    for pid in ids:
        destino = saida / pid
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "index.html").write_text(pagina(pid, por_id.get(pid), hoje),
                                            encoding="utf-8")
        print(pid, "ok" if pid in por_id else "ENCERRADA (fora do catálogo)")
    print(f"{len(ids)} página(s) local(is) em {saida} — nada publicado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
