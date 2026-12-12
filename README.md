# Mina do Garimpo

Mini jogo mobile que revela as 20 ofertas do dia, publicado de graça no
GitHub Pages. Todo dia às 11:00 de Brasília o GitHub Actions gera as
miniaturas dos produtos, monta o jogo e publica. Se a geração falhar,
o jogo do dia anterior continua no ar.

## Como ativar (uma vez só)

1. Crie um repositório **público** chamado `garimpo-mina` no GitHub.
2. Suba todos os arquivos desta pasta para o repositório.
3. No repositório, vá em **Settings > Pages** e em
   **Build and deployment > Source** escolha **GitHub Actions**.
4. Na aba **Actions**, abra **Mina do Garimpo** e clique em
   **Run workflow** para a primeira publicação.
5. Anote o link final, algo como
   `https://<seu-usuario>.github.io/garimpo-mina/`.
6. Coloque esse link na constante `JOGO_URL` do `send.js` do robô de
   WhatsApp (repositório privado), para ele entrar na mensagem de
   abertura do grupo.

## Arquivos

- `jogo.template.html` — o jogo (HTML único, mobile-first).
- `selecao.js` — regra de escolha dos 20 produtos do dia.
- `gerar_miniaturas.js` — baixa as fotos dos 20 e gera `thumbs.json`
  em base64 (aceita `--date=AAAA-MM-DD`).
- `montar_jogo.js` — embute miniaturas e produtos no template e grava
  `docs/index.html`. Falha se houver menos de 15 fotos.
- `products.json` — cópia do catálogo de ofertas.
- `.github/workflows/mina.yml` — publicação diária às 11:00 de Brasília.

## Atenção: selecao.js existe em dois repositórios

O `selecao.js` vive aqui e também no repositório privado do robô de
WhatsApp. Qualquer mudança na regra de escolha dos 20 deve ser copiada
para os dois, para o jogo e o WhatsApp mostrarem as mesmas ofertas.

Links de afiliado. Preços podem mudar.
