#!/usr/bin/env python3
"""Valida o padrão editorial Você sabia? do Mina do Garimpo.

Padrão de Carlos (2026-12-21): tom de blog prático com pegada de revista
leve; anti-repetição de título/tese/metáfora/molde; H1 variando entre
pergunta incômoda, alerta de custo escondido, comparação direta, erro de
compra e regra prática; capa fotográfica editorial; abertura de 3-4 frases;
3-4 dicas em bloco único com 2-3 frases; erro comum em 2 frases com custo
escondido; no máximo 1 dado/norma verificável ligado à compra; produtos
coerentes com frase útil; sem aviso de comissão (Carlos, 2026-12-26); FAQ com 2 perguntas;
CTA WhatsApp + link da categoria exata.

Rodar antes de publicar: python3 validar_voce_sabia.py
"""
import html
import json
import itertools
import pathlib
import re
import sys
import unicodedata

RAIZ = pathlib.Path(__file__).parent / "docs" / "voce-sabia"
CATEGORIAS = {"casa", "tech", "beleza", "cozinha", "moda", "esporte", "saude", "pet"}
PADROES_BRUTOS = [
    re.compile(r"\{&#x27;[a-z_]+&#x27;:"),
    re.compile(r"\{'[a-z_]+':"),
    re.compile(r'\{"[a-z_]+":'),
    re.compile(r"&#x27;(subtitulo|introducao)&#x27;"),
]
MOLDES_PROIBIDOS = [
    re.compile(r"\bn[aã]o\b.{0,90}\s[—-]\s", re.I),
    re.compile(r"\bn[aã]o precisa de\b.{0,80}\bprecisa\b", re.I),
    re.compile(r"\bn[aã]o [eé] falta de\b", re.I),
]
AVISO_EXATO = ("Alguns links são de afiliado e podem gerar comissão para o Garimpo, "
               "sem custo adicional para você. Preços podem mudar; confira na loja.")
STOP = {"a", "o", "as", "os", "de", "do", "da", "dos", "das", "em", "no", "na",
        "nos", "nas", "e", "ou", "para", "pra", "por", "com", "sem", "que",
        "seu", "sua", "seus", "suas", "um", "uma", "ao", "à"}


def limpo(fragmento):
    texto = re.sub(r"<[^>]+>", " ", fragmento)
    return re.sub(r"\s+", " ", html.unescape(texto)).strip()


def frases(texto):
    return len(re.findall(r"[.!?](?:[\"'”)]?\s|$)", limpo(texto)))


def tokens(titulo):
    normalizado = unicodedata.normalize("NFKD", titulo.lower())
    normalizado = "".join(c for c in normalizado if not unicodedata.combining(c))
    return {t for t in re.findall(r"[a-z0-9]+", normalizado) if t not in STOP and len(t) > 2}


def formato_h1(titulo):
    t = titulo.lower()
    if titulo.rstrip().endswith("?"):
        return "pergunta/comparação"
    if re.search(r"\b(erro|vacilo|troca|encostado|parado|veterin[aá]rio|custando|encarecendo)\b", t):
        return "erro/alerta de custo"
    if re.search(r"^(antes de|meça|leia|conte|confira|compare|organizar|economizar)\b", t):
        return "regra prática"
    return "afirmação editorial"


def main():
    artigos = sorted(RAIZ.glob("*/index.html"))
    if not artigos:
        print("ERRO: nenhum artigo em", RAIZ)
        return 1
    erros = []
    titulos = {}
    contrato_path = RAIZ.parent.parent / "voce_sabia_contrato.json"
    historico_path = RAIZ / "historico-editorial.json"
    contrato = json.loads(contrato_path.read_text(encoding="utf-8")) if contrato_path.exists() else {}
    historico = json.loads(historico_path.read_text(encoding="utf-8")).get("artigos", []) if historico_path.exists() else []
    formatos = contrato.get("formatos", [])
    formato_ids = [f.get("id") for f in formatos]
    if len(formatos) != 20 or len(set(formato_ids)) != 20:
        erros.append("contrato deve ter exatamente 20 formatos únicos")
    for formato in formatos:
        arq = formato.get("arquitetura", {})
        if not all(arq.get(k) for k in ("abertura", "dicas", "erro_comum", "produtos", "faq")):
            erros.append(f"formato {formato.get('id')}: arquitetura incompleta")
    if contrato.get("aviso_unico_exato"):
        erros.append("contrato: aviso de comissão removido em 2026-12-26, não reintroduzir")
    if contrato.get("imagem", {}).get("fallback") != "/preview.png":
        erros.append("contrato: fallback de imagem deve ser /preview.png")
    hist_por_slug = {h.get("slug"): h for h in historico}
    if len(historico) != len(hist_por_slug):
        erros.append("histórico editorial com slug duplicado")
    for i, entrada in enumerate(historico):
        for campo in ("titulo", "formato", "categoria", "slug", "imagem", "atualizado_em"):
            if not entrada.get(campo):
                erros.append(f"histórico {entrada.get('slug')}: sem metadado {campo}")
        if entrada.get("formato") not in formato_ids:
            erros.append(f"histórico {entrada.get('slug')}: formato fora do catálogo de 20")
        if entrada.get("aviso"):
            erros.append(f"histórico {entrada.get('slug')}: aviso de comissão removido em 2026-12-26")
        if entrada.get("imagem", {}).get("fallback") != "/preview.png":
            erros.append(f"histórico {entrada.get('slug')}: imagem sem fallback /preview.png")
        if entrada.get("formato") in [h.get("formato") for h in historico[max(0, i-5):i]]:
            erros.append(f"rotação: formato {entrada.get('formato')} repetido nos últimos 5 em {entrada.get('slug')}")
        if (entrada.get("formato"), entrada.get("categoria")) in [(h.get("formato"), h.get("categoria")) for h in historico[max(0, i-20):i]]:
            erros.append(f"rotação: formato+categoria repetidos nos últimos 20 em {entrada.get('slug')}")
    for p in artigos:
        slug = p.parent.name
        texto = p.read_text(encoding="utf-8", errors="ignore")
        corpo = re.sub(r"<script.*?</script>", "", texto, flags=re.S)
        for padrao in PADROES_BRUTOS:
            if padrao.search(corpo):
                erros.append(f"{slug}: estrutura bruta visível ({padrao.pattern})")
        m_h1 = re.search(r"<h1[^>]*>(.*?)</h1>", corpo, flags=re.S)
        if not m_h1 or "<h2" not in corpo:
            erros.append(f"{slug}: sem h1/h2 editorial")
            continue
        h1 = limpo(m_h1.group(1))
        titulos[slug] = h1
        for molde in MOLDES_PROIBIDOS:
            if molde.search(h1):
                erros.append(f"{slug}: H1 repete molde proibido do histórico: {h1}")
        m_capa = re.search(r'<img[^>]+class="capa"[^>]*>', corpo)
        if not m_capa:
            erros.append(f"{slug}: sem capa editorial")
        else:
            capa = m_capa.group(0)
            if ".svg" in capa or "/voce-sabia/guias/" in capa:
                erros.append(f"{slug}: capa não pode ser ícone/SVG genérico")
            if not re.search(r'src="(data:image/(webp|jpeg|png)|[^"]+\.(webp|jpe?g|png))', capa):
                erros.append(f"{slug}: capa deve ser fotografia editorial")
        if "aspect-ratio" not in corpo or "object-fit:cover" not in corpo.replace(" ", ""):
            erros.append(f"{slug}: capa sem aspect-ratio/object-fit cover")
        depois_h1 = corpo[m_h1.end():]
        m_abertura = re.search(r"<p[^>]*>(.*?)</p>", depois_h1, flags=re.S)
        if not m_abertura or not 3 <= frases(m_abertura.group(1)) <= 4:
            erros.append(f"{slug}: abertura deve ter 3-4 frases")
        dicas = re.findall(r"<li><strong>.*?</strong>\s*.*?</li>", corpo, flags=re.S)
        # Redação nova (Carlos, 2026-12-26): tabela comparativa substitui a lista de dicas.
        if not 3 <= len(dicas) <= 4 and "<table" not in corpo:
            erros.append(f"{slug}: dicas devem ser 3-4 blocos únicos negrito+texto")
        for dica in dicas:
            if not 2 <= frases(dica) <= 3:
                erros.append(f"{slug}: dica fora de 2-3 frases: {limpo(dica)[:70]}")
        # Regras de redacao 2026-12-25: sem 'Dica de ouro' obrigatoria.
        m_erro = re.search(r"<h2[^>]*>Erro comum</h2>\s*<p[^>]*>(.*?)</p>", corpo, flags=re.S)
        # Redação nova (Carlos, 2026-12-26): seção de armadilhas do anúncio substitui o erro comum.
        if (not m_erro or frases(m_erro.group(1)) != 2) and "Armadilhas do anúncio" not in corpo:
            erros.append(f"{slug}: erro comum deve ter 2 frases com custo escondido")
        dados = re.findall(r'<[^>]+class="[^"]*dado-norma[^"]*"[^>]*>(.*?)</(?:p|aside|div)>', corpo, flags=re.S)
        if len(dados) > 1:
            erros.append(f"{slug}: máximo de 1 dado/norma por artigo")
        for dado in dados:
            if "href=" not in dado:
                erros.append(f"{slug}: dado/norma sem fonte verificável linkada")
            if not re.search(r"\b(compr|escolh|confer|antes de|rótulo|selo|peso|validade)\b", limpo(dado), flags=re.I):
                erros.append(f"{slug}: dado/norma não ligado a decisão prática de compra")
        if "Produto coerente com o guia" in corpo:
            erros.append(f"{slug}: frase genérica de produto proibida")
        if "Alguns links são de afiliado" in corpo or "podem gerar comissão" in corpo:
            erros.append(f"{slug}: aviso de comissão proibido (Carlos, 2026-12-26)")
        perguntas = re.findall(r"<h3[^>]*>(.*?)</h3>\s*<p[^>]*>(.*?)</p>", corpo, flags=re.S)
        # Redação nova (Carlos, 2026-12-26): FAQ com 3 perguntas; artigos antigos têm 2.
        if not 2 <= len(perguntas) <= 3:
            erros.append(f"{slug}: FAQ deve ter 2-3 perguntas")
        for _pergunta, resposta in perguntas:
            # Redação nova (Carlos, 2026-12-26): resposta de FAQ pode explicar, teto de 5 frases.
            if frases(resposta) > 5:
                erros.append(f"{slug}: resposta do FAQ acima de 5 frases")
        if "Entrar no grupo do WhatsApp" not in corpo:
            erros.append(f"{slug}: fechamento sem CTA do grupo do WhatsApp")
        if not re.search(r'href="/#explorar-(%s)"' % "|".join(sorted(CATEGORIAS)), corpo):
            erros.append(f"{slug}: fechamento sem link da categoria exata")
        if "minadogarimpo.disqus.com/embed.js" not in texto:
            erros.append(f"{slug}: sem Disqus minadogarimpo")
        if f'rel="canonical" href="https://minadogarimpo.com.br/voce-sabia/{slug}/"' not in texto:
            erros.append(f"{slug}: canonical divergente do slug publicado")
        if AVISO_EXATO in corpo:
            erros.append(f"{slug}: aviso de comissão proibido (Carlos, 2026-12-26)")
        entrada = hist_por_slug.get(slug)
        if not entrada:
            erros.append(f"{slug}: fora do histórico editorial")
        else:
            if entrada.get("titulo") != h1:
                erros.append(f"{slug}: título do histórico difere do H1")
            for nome, valor in (("categoria", entrada.get("categoria")), ("formato", entrada.get("formato")),
                                ("slug", slug), ("atualizado-em", entrada.get("atualizado_em"))):
                if f'name="garimpo:{nome}" content="{valor}"' not in texto:
                    erros.append(f"{slug}: metadado garimpo:{nome} ausente/divergente")
            if 'name="garimpo:imagem" content="fotografia-editorial-webp;fallback=/preview.png"' not in texto:
                erros.append(f"{slug}: metadado de imagem/fallback ausente")

        if m_capa and "onerror=" not in m_capa.group(0) or (m_capa and "/preview.png" not in m_capa.group(0)):
            erros.append(f"{slug}: capa sem fallback /preview.png")
        # Higiene de listas com mais de 3 itens.
        for lista in re.findall(r"<(?:ul|ol)[^>]*>(.*?)</(?:ul|ol)>", corpo, flags=re.S):
            itens = re.findall(r"<li>(.*?)</li>", lista, flags=re.S)
            if len(itens) > 3:
                titulos_itens = []
                for item in itens:
                    if "<strong>" not in item or "<br" in item or not limpo(item):
                        erros.append(f"{slug}: lista >3 com item sem bloco único negrito+texto")
                    if not 2 <= frases(item) <= 3:
                        erros.append(f"{slug}: lista >3 com item fora de 2-3 frases")
                    m_titulo_item = re.search(r"<strong>(.*?)</strong>", item, flags=re.S)
                    if m_titulo_item:
                        titulos_itens.append(limpo(m_titulo_item.group(1)).lower())
                if len(titulos_itens) != len(set(titulos_itens)):
                    erros.append(f"{slug}: lista >3 com título de item repetido")
    for (slug_a, titulo_a), (slug_b, titulo_b) in itertools.combinations(titulos.items(), 2):
        a, b = tokens(titulo_a), tokens(titulo_b)
        if a and b and len(a & b) / len(a | b) >= 0.55:
            erros.append(f"títulos parecidos demais: {slug_a} x {slug_b}")
    if set(hist_por_slug) != set(titulos):
        erros.append("histórico editorial difere dos artigos publicados")
    formatos = {formato_h1(t) for t in titulos.values()}
    if len(titulos) >= 8 and len(formatos) < 3:
        erros.append(f"H1 sem variedade de formato: {sorted(formatos)}")
    indice = (RAIZ / "index.html").read_text(encoding="utf-8", errors="ignore")
    slugs_indice = []
    for card in re.findall(r'<article class="card"[^>]*>.*?</article>', indice, flags=re.S):
        m = re.search(r'href="/voce-sabia/([a-z0-9-]+)/"', card)
        if not m:
            erros.append("card do índice sem slug de artigo")
            continue
        slugs_indice.append(m.group(1))
        for marca in ("<img", "<h2>", "<p>", 'class="selo"', "Ler guia"):
            if marca not in card:
                erros.append(f"{m.group(1)}: card do índice sem {marca}")
        m_titulo_card = re.search(r"<h2[^>]*>(.*?)</h2>", card, flags=re.S)
        if m_titulo_card and limpo(m_titulo_card.group(1)) != titulos.get(m.group(1)):
            erros.append(f"{m.group(1)}: título do card difere do H1 do artigo")
    if sorted(slugs_indice) != sorted(p.parent.name for p in artigos):
        erros.append("índice Você sabia difere dos artigos publicados")
    if len(slugs_indice) != len(set(slugs_indice)):
        erros.append("índice Você sabia com artigo duplicado")

    # Trava do índice (2026-12-24): cards balanceados, sem card dentro de card,
    # contagem do índice = histórico = artigos, e sitemap com todos os slugs.
    aberturas = [m.start() for m in re.finditer(r'<article class="card"', indice)]
    fechamentos = [m.start() for m in re.finditer(r'</article>', indice)]
    if len(aberturas) != len(fechamentos):
        erros.append(f"índice com cards desbalanceados: {len(aberturas)} aberturas x {len(fechamentos)} fechamentos")
    else:
        for i, (abre, fecha) in enumerate(zip(aberturas, fechamentos)):
            if abre > fecha or (i + 1 < len(aberturas) and aberturas[i + 1] < fecha):
                erros.append("índice com card aninhado dentro de outro card")
                break
    if len(slugs_indice) != len(historico) or set(slugs_indice) != set(hist_por_slug):
        erros.append(f"índice ({len(slugs_indice)} cards) difere do histórico editorial ({len(historico)} artigos)")
    sitemap_path = RAIZ.parent / "sitemap.xml"
    if sitemap_path.exists():
        sitemap = sitemap_path.read_text(encoding="utf-8", errors="ignore")
        slugs_sitemap = re.findall(r"minadogarimpo\.com\.br/voce-sabia/([a-z0-9-]+)/", sitemap)
        if sorted(slugs_sitemap) != sorted(hist_por_slug):
            erros.append("sitemap difere do histórico editorial nos slugs de Você sabia?")
    home_path = RAIZ.parent / "index.html"
    if home_path.exists():
        home = home_path.read_text(encoding="utf-8", errors="ignore")
        for marca in ("fetch('voce-sabia/'", "article.card", "data-sabia-play", "Ler guia"):
            if marca not in home:
                erros.append(f"home/Garimpo Play sem integração automática: {marca}")
    if erros:
        print("FALHOU:")
        print("\n".join(erros))
        return 1
    print(f"OK: {len(artigos)} artigos no padrão editorial; {len(slugs_indice)} cards alimentam o Garimpo Play; formatos de H1: {', '.join(sorted(formatos))}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
