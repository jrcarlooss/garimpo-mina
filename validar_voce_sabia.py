#!/usr/bin/env python3
"""Valida o padrão editorial Você sabia? do Mina do Garimpo.

Padrão de Carlos (2026-12-21): tom de blog prático com pegada de revista
leve; anti-repetição de título/tese/metáfora/molde; H1 variando entre
pergunta incômoda, alerta de custo escondido, comparação direta, erro de
compra e regra prática; capa fotográfica editorial; abertura de 3-4 frases;
3-4 dicas em bloco único com 2-3 frases; erro comum em 2 frases com custo
escondido; no máximo 1 dado/norma verificável ligado à compra; produtos
coerentes com frase útil; aviso afiliado/preço único; FAQ com 2 perguntas;
CTA WhatsApp + link da categoria exata.

Rodar antes de publicar: python3 validar_voce_sabia.py
"""
import html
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
        if not 3 <= len(dicas) <= 4:
            erros.append(f"{slug}: dicas devem ser 3-4 blocos únicos negrito+texto")
        for dica in dicas:
            if not 2 <= frases(dica) <= 3:
                erros.append(f"{slug}: dica fora de 2-3 frases: {limpo(dica)[:70]}")
        if "Dica de ouro" not in corpo:
            erros.append(f"{slug}: sem Dica de ouro")
        m_erro = re.search(r"<h2[^>]*>Erro comum</h2>\s*<p[^>]*>(.*?)</p>", corpo, flags=re.S)
        if not m_erro or frases(m_erro.group(1)) != 2:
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
        if corpo.count("Alguns links são de afiliado") != 1:
            erros.append(f"{slug}: aviso afiliado/preço deve ser único abaixo dos cards")
        perguntas = re.findall(r"<h3[^>]*>(.*?)</h3>\s*<p[^>]*>(.*?)</p>", corpo, flags=re.S)
        if len(perguntas) != 2:
            erros.append(f"{slug}: FAQ deve ter 2 perguntas")
        for _pergunta, resposta in perguntas:
            if frases(resposta) > 3:
                erros.append(f"{slug}: resposta do FAQ acima de 3 frases")
        if "Entrar no grupo do WhatsApp" not in corpo:
            erros.append(f"{slug}: fechamento sem CTA do grupo do WhatsApp")
        if not re.search(r'href="/#explorar-(%s)"' % "|".join(sorted(CATEGORIAS)), corpo):
            erros.append(f"{slug}: fechamento sem link da categoria exata")
        if "minadogarimpo.disqus.com/embed.js" not in texto:
            erros.append(f"{slug}: sem Disqus minadogarimpo")
        if f'rel="canonical" href="https://minadogarimpo.com.br/voce-sabia/{slug}/"' not in texto:
            erros.append(f"{slug}: canonical divergente do slug publicado")
    for (slug_a, titulo_a), (slug_b, titulo_b) in itertools.combinations(titulos.items(), 2):
        a, b = tokens(titulo_a), tokens(titulo_b)
        if a and b and len(a & b) / len(a | b) >= 0.55:
            erros.append(f"títulos parecidos demais: {slug_a} x {slug_b}")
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
