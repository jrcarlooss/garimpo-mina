#!/usr/bin/env python3
"""Gera pacote diário de pins (Plano B). Nunca publica nada.

Modos:
  --dry-run    gera o pacote em pinterest/pacote-AAAA-MM-DD/ e mostra o
               resumo, mas NÃO grava no log (nada fica reservado).
  --aprovacao  (padrão) gera o pacote e registra no log com
               status "rascunho", aguardando o OK do Carlos para importar
               em lote/agendar no Pinterest.
Trava: PINTEREST_ENABLED precisa ser "true" para gerar; qualquer outro
valor pausa tudo e sai sem erro. Sem token: Plano B não usa a API.
Idempotência: mesma data + mesmo produto nunca duplica no log nem no CSV.
"""
import argparse, csv, hashlib, io, json, os, sys, textwrap, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent.parent
PIN_DIR = BASE / "pinterest"
LOG = PIN_DIR / "pinterest-log.json"
SITE = "https://minadogarimpo.com.br"

# Nomes EXATOS dos boards do guia (pinterest/guia.md) — precisam existir
# na conta com esses nomes para a importação em lote funcionar.
BOARDS = {
    "eletro": "Eletrodomésticos em Oferta",
    "casa": "Casa e Cozinha",
    "informatica": "Eletrônicos e Informática",
    "beleza": "Beleza e Cuidados",
    "moda": "Moda em Oferta",
    "esporte": "Esporte e Fitness",
    "suplementos": "Suplementos",
    "prata": "Prata 925 e Joias",
}
BOARD_JOGO = "Jogo de Ofertas Mina do Garimpo"
BOARD_SLUG = {v: k for k, v in [
    ("eletrodomesticos", BOARDS["eletro"]), ("casa-e-cozinha", BOARDS["casa"]),
    ("eletronicos-e-informatica", BOARDS["informatica"]),
    ("beleza-e-cuidados", BOARDS["beleza"]), ("moda", BOARDS["moda"]),
    ("esporte-e-fitness", BOARDS["esporte"]),
    ("suplementos", BOARDS["suplementos"]),
    ("prata-925-e-joias", BOARDS["prata"]), ("jogo-de-ofertas", BOARD_JOGO)]}

TITULOS = [
    "{nome} com desconto | Achado do dia",
    "Oferta: {nome} na {loja}",
    "{nome} — vale conferir a oferta",
]
DESCRICOES = [
    "Achado garimpado na {loja}: {nome}. Toque para ver a oferta no site. "
    "Link de afiliado, ganho comissão sem custo extra para você. "
    "Preços podem mudar. Confira na loja. #ofertas #achadinhos #promocao",
    "Garimpamos esta oferta para você: {nome}. Veja os detalhes e o link "
    "da loja. Link de afiliado. Preços podem mudar. Confira na loja antes "
    "de comprar. #garimpo #desconto #ofertasdodia",
    "Mais um tesouro da Mina do Garimpo: {nome} na {loja}. Clique e "
    "confira na loja. Link de afiliado. Preços podem mudar. Confira na "
    "loja. #achados #oferta #minadogarimpo",
]


def desconto(p):
    if p.get("old") and p["old"] > p.get("price", 0) > 0:
        return round((1 - p["price"] / p["old"]) * 100)
    return 0


def carregar_log():
    if LOG.exists():
        return json.loads(LOG.read_text(encoding="utf-8"))
    return []


LOJAS_AWIN = ("nike", "adidas", "puma", "reserva", "phyto", "mizuno",
              "lauri", "decathlon", "fossil", "monte carlo", "soldiers",
              "gigantec", "guess", "shark-ninja", "shark ninja", "animale",
              "cama in box", "gama", "leveros", "vivara")


def prioridade_loja(p):
    """Carlos 2026-12-21 17:34: 70%+ fura a fila, depois Shopee, SHEIN,
    Mercado Livre, Magalu, Awin e Amazon. No Pinterest 70%+ continua
    fora (lendário/suspeito nunca vira pin), então a fila efetiva é
    Shopee > SHEIN > Mercado Livre > Magalu > Awin > Amazon."""
    loja = str(p.get("store") or "").lower()
    if "shopee" in loja:
        return 1
    if "shein" in loja:
        return 2
    if "mercado livre" in loja:
        return 3
    if "magalu" in loja or "magazine" in loja:
        return 4
    if any(nome in loja for nome in LOJAS_AWIN):
        return 5
    if "amazon" in loja:
        return 6
    return 7


def selecionar(produtos, log, dia, n):
    """Sem lendário, sem repetir produto em 30 dias, categorias variadas.
    SHEIN só com onelink de afiliado confirmado, foto, preço e desconto
    válido (>= 15%, regra geral da seleção)."""
    recentes = {e["id"] for e in log
                if e.get("id") != "jogo-mina-do-garimpo"
                and dia - timedelta(days=30) <= date.fromisoformat(e["data"]) < dia}
    cand = []
    for p in produtos:
        d = desconto(p)
        if p.get("lendario") or d >= 70:      # lendário/suspeito: nunca
            continue
        if not p.get("affiliate") or not str(p.get("img", "")).startswith("http"):
            continue
        if not str(p.get("url", "")).startswith("http") or p.get("price", 0) <= 0:
            continue
        if d < 15 or p["id"] in recentes:
            continue
        if "shein" in str(p.get("store") or "").lower() and not str(
                p.get("url", "")).lower().startswith(
                "https://onelink.shein.com/"):
            continue
        cand.append({**p, "desc": d})
    cand.sort(key=lambda p: (prioridade_loja(p), -p["desc"], p["id"]))
    sel, cats = [], set()
    for p in cand:                            # 1ª passada: 1 por categoria
        if p["cat"] in cats:
            continue
        cats.add(p["cat"]); sel.append(p)
        if len(sel) == n:
            return sel
    for p in cand:                            # completa se faltar
        if p not in sel:
            sel.append(p)
        if len(sel) == n:
            break
    return sel


def fonte(sz):
    from PIL import ImageFont
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def gerar_imagem(destino, titulo_img, foto_url, linha_desconto, selo, cta):
    """Modelo aprovado 1000x1500: roxo/laranja, sem preço na imagem."""
    from PIL import Image, ImageDraw
    PURPLE, ORANGE, DARK, WHITE = (168, 85, 247), (251, 146, 60), (24, 16, 38), (255, 255, 255)
    img = Image.new("RGB", (1000, 1500), DARK)
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, 1000, 150], fill=PURPLE)
    dr.text((60, 45), "MINA DO GARIMPO", font=fonte(52), fill=WHITE)
    dr.rounded_rectangle([60, 185, 60 + 40 + dr.textlength(selo, font=fonte(42)), 265],
                         radius=40, fill=ORANGE)
    dr.text((95, 202), selo, font=fonte(42), fill=DARK)
    foto_ok = False
    if foto_url:
        try:
            req = urllib.request.Request(foto_url, headers={"User-Agent": "Mozilla/5.0"})
            ph = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGB")
            ph.thumbnail((880, 720))
            card = Image.new("RGB", (880, 720), WHITE)
            card.paste(ph, ((880 - ph.width) // 2, (720 - ph.height) // 2))
            img.paste(card, (60, 300)); foto_ok = True
        except Exception:
            foto_ok = False
    if not foto_ok:
        dr.rectangle([60, 300, 940, 1020], fill=(60, 45, 90))
        dr.text((90, 620), "Ofertas escondidas", font=fonte(48), fill=WHITE)
        dr.text((90, 690), "para desenterrar", font=fonte(48), fill=WHITE)
    y = 1060
    for linha in textwrap.wrap(titulo_img[:70], 26)[:3]:
        dr.text((60, y), linha, font=fonte(54), fill=WHITE); y += 66
    if linha_desconto:
        dr.text((60, 1280), linha_desconto, font=fonte(44), fill=ORANGE)
    dr.rounded_rectangle([60, 1350, 940, 1450], radius=50, fill=PURPLE)
    dr.text(((1000 - dr.textlength(cta, font=fonte(52))) / 2, 1378), cta,
            font=fonte(52), fill=WHITE)
    img.save(destino)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None, help="pins do dia (máx 5)")
    ap.add_argument("--semana", type=int, default=1,
                    help="rampa: semana 1 = 1/dia, semana 2 = 2/dia")
    ap.add_argument("--data", default=None, help="AAAA-MM-DD (padrão: hoje, Brasília)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--aprovacao", action="store_true",
                    help="gera rascunhos e grava log; nada é publicado")
    args = ap.parse_args()

    if os.environ.get("PINTEREST_ENABLED", "").lower() != "true":
        print("PINTEREST_ENABLED != true: pausado, nada gerado.")
        return 0
    dia = (date.fromisoformat(args.data) if args.data
           else datetime.now(ZoneInfo("America/Sao_Paulo")).date())
    n = args.n if args.n is not None else (1 if args.semana <= 1 else 2)
    if not 1 <= n <= 5:
        print("Erro: --n deve ficar entre 1 e 5 (limite diário).", file=sys.stderr)
        return 1

    produtos = json.loads((BASE / "products.json").read_text(encoding="utf-8"))
    if isinstance(produtos, dict):
        produtos = produtos.get("products", [])
    log = carregar_log()
    ja_hoje = [e for e in log if e["data"] == dia.isoformat()]
    if ja_hoje and not args.dry_run:
        print(f"Já existem {len(ja_hoje)} pin(s) registrados em {dia}; "
              "idempotência: nada duplicado.")
        return 0

    pacote = PIN_DIR / f"pacote-{dia.isoformat()}"
    pacote.mkdir(parents=True, exist_ok=True)
    total_anterior = len(log)
    selecionados = selecionar(produtos, log, dia, n)
    if len(selecionados) < n:
        print(f"Erro: só {len(selecionados)} oferta(s) válida(s) para {n} pin(s).",
              file=sys.stderr)
        return 1

    linhas, manifest, novos = [], [], []
    # 15:00 de Brasília = 18:00 UTC (sem horário de verão)
    publish_utc = f"{dia.isoformat()}T18:00:00Z"
    for i, p in enumerate(selecionados):
        posicao = total_anterior + i + 1
        modelo = (posicao - 1) % 3 + 1
        if posicao % 5 == 0:
            # 1 em cada 5: pin do jogo, sem revelar nenhuma oferta
            board, pid = BOARD_JOGO, "jogo-mina-do-garimpo"
            titulo = "Mina do Garimpo: jogo de ofertas escondidas"
            descricao = ("Arraste a lanterna, ache os brilhos e desenterre "
                         "as ofertas do dia. Link de afiliado nas ofertas. "
                         "Preços podem mudar. Confira na loja. "
                         "#jogodeofertas #achadinhos #minadogarimpo")
            alt = ("Arte da Mina do Garimpo em fundo roxo, selo Jogo de "
                   "Ofertas e botão Jogar agora, sem mostrar nenhuma oferta")
            link = (f"{SITE}/?utm_source=pinterest&utm_medium=pin"
                    f"&utm_campaign={dia.isoformat()}"
                    f"&utm_content=jogo-de-ofertas-modelo{modelo}")
            arquivo = f"pin-{dia.isoformat()}-jogo-mina-do-garimpo.png"
            gerar_imagem(pacote / arquivo, "Jogo de ofertas escondidas",
                         None, "Novos tesouros todos os dias",
                         "JOGO DE OFERTAS", "Jogar agora")
            destino_tipo = "jogo"
        else:
            board = BOARDS.get(p["cat"], "Ofertas do Dia")
            pid = p["id"]
            titulo = TITULOS[modelo - 1].format(nome=p["name"], loja=p["store"])[:100]
            descricao = DESCRICOES[modelo - 1].format(
                nome=p["name"], loja=p["store"])[:500]
            alt = (f"Foto de {p['name']} em fundo roxo da Mina do Garimpo, "
                   "selo Achado do Dia e botão Ver oferta")
            utm = (f"utm_source=pinterest&utm_medium=pin"
                   f"&utm_campaign={dia.isoformat()}"
                   f"&utm_content={BOARD_SLUG[board]}-modelo{modelo}")
            # ~80% página /oferta/ID/ no site, ~20% link direto de afiliado
            direto = int(hashlib.md5(f"{dia}:{pid}".encode()).hexdigest(), 16) % 5 == 4
            if direto:
                sep = "&" if "?" in p["url"] else "?"
                link, destino_tipo = f"{p['url']}{sep}{utm}", "direto"
            else:
                link = f"{SITE}/oferta/{pid}/?{utm}"
                destino_tipo = "oferta"
            arquivo = f"pin-{dia.isoformat()}-{pid}.png"
            gerar_imagem(pacote / arquivo, p["name"], p["img"],
                         f"Cerca de {p['desc']}% off em {dia:%d/%m}",
                         "ACHADO DO DIA", "Ver oferta")
        media_url = f"{SITE}/pinterest/pins/{arquivo}"
        linhas.append({"Title": titulo, "Media URL": media_url,
                       "Pinterest board": board, "Description": descricao,
                       "Link": link, "Publish date": publish_utc})
        entrada = {"id": pid, "data": dia.isoformat(), "pin_id": None,
                   "status": "rascunho", "board": board, "titulo": titulo,
                   "link": link, "media_url": media_url,
                   "modelo": modelo, "destino": destino_tipo}
        manifest.append({**entrada, "descricao": descricao, "alt_text": alt,
                         "arquivo_local": arquivo})
        novos.append(entrada)

    with open(pacote / "pins.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader(); w.writerows(linhas)
    (pacote / "pacote.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    if args.dry_run:
        print(f"DRY-RUN {dia}: {len(novos)} pin(s) em {pacote} "
              "(log NÃO gravado, nada publicado).")
    else:
        tmp = LOG.with_suffix(".tmp")
        tmp.write_text(json.dumps(log + novos, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(LOG)
        print(f"APROVAÇÃO {dia}: {len(novos)} rascunho(s) em {pacote}, "
              f"log atualizado ({LOG.name}). Nada publicado; aguardando OK.")
    for e in novos:
        print(f" - {e['id']} | {e['board']} | {e['destino']} | {e['titulo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
