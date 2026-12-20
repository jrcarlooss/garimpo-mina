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
    if erros:
        print("FALHOU:")
        print("\n".join(erros))
        return 1
    print(f"OK: {len(artigos)} artigos sem estrutura bruta visível.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
