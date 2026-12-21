#!/usr/bin/env python3
"""Valida os artigos Você sabia gerados em docs/voce-sabia/.

Falha se algum artigo exibir estrutura de dados bruta (dict/lista Python
ou JSON) como texto — ex.: {'subtitulo': ..., 'introducao': ...} — em vez
do texto editorial formatado. Rodar antes de publicar:

    python3 validar_voce_sabia.py
"""
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).parent / "docs" / "voce-sabia"
PADROES_BRUTOS = [
    re.compile(r"\{&#x27;[a-z_]+&#x27;:"),   # {'chave': ...} escapado
    re.compile(r"\{'[a-z_]+':"),             # {'chave': ...}
    re.compile(r'\{"[a-z_]+":'),             # {"chave": ...}
    re.compile(r"&#x27;(subtitulo|introducao)&#x27;"),
]

def main() -> int:
    artigos = sorted(RAIZ.glob("*/index.html"))
    if not artigos:
        print("ERRO: nenhum artigo em", RAIZ)
        return 1
    erros = []
    for p in artigos:
        texto = p.read_text(encoding="utf-8", errors="ignore")
        # ignora scripts (JSON-LD, GA4) — o bug é texto visível no corpo
        corpo = re.sub(r"<script.*?</script>", "", texto, flags=re.S)
        for padrao in PADROES_BRUTOS:
            if padrao.search(corpo):
                erros.append(f"{p.parent.name}: estrutura bruta visível ({padrao.pattern})")
        if "<h1>" not in corpo or "<h2>" not in corpo:
            erros.append(f"{p.parent.name}: sem h1/h2 editorial")
        # Padrão editorial obrigatório (Carlos, 2026-12-21) nos guias âncora
        if p.parent.name.startswith("guia-"):
            if "/voce-sabia/guias/" in corpo or ".svg" in re.search(r'class="capa"[^>]*', corpo).group(0):
                erros.append(f"{p.parent.name}: capa não pode ser ícone/SVG genérico")
            if 'class="capa" src="data:image/webp' not in corpo:
                erros.append(f"{p.parent.name}: capa deve ser fotografia editorial WebP")
            if "Produto coerente com o guia" in corpo:
                erros.append(f"{p.parent.name}: frase genérica de produto proibida")
            if corpo.count("Alguns links são de afiliado") != 1:
                erros.append(f"{p.parent.name}: aviso afiliado/preço deve ser único")
            if "Dica de ouro" not in corpo:
                erros.append(f"{p.parent.name}: sem Dica de ouro")
            dicas = re.findall(r"<li><strong>.*?</strong> .*?</li>", corpo, flags=re.S)
            if not 3 <= len(dicas) <= 4:
                erros.append(f"{p.parent.name}: dicas devem ser 3-4 blocos únicos negrito+texto")
            if len(re.findall(r"<h3>.*?</h3>", corpo)) != 2:
                erros.append(f"{p.parent.name}: FAQ deve ter 2 perguntas")
            if "Entrar no grupo do WhatsApp" not in corpo or "#explorar-" not in corpo:
                erros.append(f"{p.parent.name}: fechamento sem WhatsApp/categoria")
            if "minadogarimpo.disqus.com/embed.js" not in texto:
                erros.append(f"{p.parent.name}: sem Disqus minadogarimpo")

    if erros:
        print("FALHOU:")
        print("\n".join(erros))
        return 1
    # Garimpo Play deriva os cards deste índice: artigo diário publicado
    # sem card aqui não entraria automaticamente no Play.
    indice = (RAIZ / "index.html").read_text(encoding="utf-8", errors="ignore")
    slugs_indice = []
    for card in re.findall(r'<article class="card">.*?</article>', indice, flags=re.S):
        m = re.search(r'href="/voce-sabia/([a-z0-9-]+)/"', card)
        if not m:
            erros.append("card do índice sem slug de artigo")
            continue
        slugs_indice.append(m.group(1))
        for marca in ("<img", "<h2>", "<p>", 'class="selo"', "Ler guia"):
            if marca not in card:
                erros.append(f"{m.group(1)}: card do índice sem {marca}")
    if sorted(slugs_indice) != sorted(p.parent.name for p in artigos):
        erros.append("índice Você sabia difere dos artigos publicados")
    if len(slugs_indice) != len(set(slugs_indice)):
        erros.append("índice Você sabia com artigo duplicado")
    home = (RAIZ.parent / "index.html").read_text(encoding="utf-8", errors="ignore")
    for marca in ("fetch('voce-sabia/'", "article.card", "data-sabia-play", "Ler guia"):
        if marca not in home:
            erros.append(f"home/Garimpo Play sem integração automática: {marca}")
    if erros:
        print("FALHOU:")
        print("\n".join(erros))
        return 1
    print(f"OK: {len(artigos)} artigos; {len(slugs_indice)} cards alimentam o Garimpo Play.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
