#!/usr/bin/env node
"use strict";
/* =====================================================================
   gerar_miniaturas.js — Mina do Garimpo
   Baixa a foto dos 20 produtos do dia, reduz para miniatura JPEG em
   base64 e grava thumbs.json { "<id>": "data:image/jpeg;base64,..." }.
   O jogo embute esse JSON (const THUMBS) e não faz nenhuma requisição
   de imagem externa.

   Uso:
     node gerar_miniaturas.js                  (dia vigente, Brasília, vira às 12h)
     node gerar_miniaturas.js --date=2026-12-13
     node gerar_miniaturas.js --products=caminho/products.json --out=thumbs.json

   Requer sharp:  npm install sharp
   ===================================================================== */
const fs = require("fs");
const path = require("path");

/* ---------- constantes (as mesmas do jogo) ---------- */
const { MIN_DISCOUNT, MAX_DISCOUNT_SUSPECT, MAX_OLD_RATIO, TOTAL,
        desconto, todayBRT, selecionarDetalhado } = require("./selecao");
const THUMB_MAX_PX = 240;     // maior lado da miniatura
const THUMB_QUALITY = 70;     // qualidade JPEG
const THUMB_MAX_KB = 12;      // meta de peso por foto
const TOTAL_MAX_KB = 250;     // meta de peso do thumbs.json
const USER_AGENT = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 " +
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";

/* sharp: tenta local, depois o node_modules do robô de WhatsApp */
let sharp = null;
for (const candidato of ["sharp",
    path.join(__dirname, "..", "garimpo-whatsapp-bot", "node_modules", "sharp"),
    path.join(__dirname, "..", "..", "garimpo-whatsapp-bot", "node_modules", "sharp")]) {
  try { sharp = require(candidato); break; } catch (e) { /* tenta o próximo */ }
}
if (!sharp) {
  console.error("sharp não encontrado. Instale com: npm install sharp");
  process.exit(1);
}

/* ---------- argumentos ---------- */
const args = {};
process.argv.slice(2).forEach(a => {
  const m = a.match(/^--([^=]+)=(.*)$/);
  if (m) args[m[1]] = m[2];
});
function acharProducts() {
  if (args.products) return args.products;
  const candidatos = [
    path.join(__dirname, "products.json"),
    path.join(__dirname, "..", "garimpo-whatsapp-bot", "products.json"),
    path.join(__dirname, "..", "..", "garimpo-whatsapp-bot", "products.json"),
    path.join(process.cwd(), "products.json"),
  ];
  return candidatos.find(c => fs.existsSync(c)) || candidatos[0];
}
const PRODUCTS_FILE = acharProducts();
const OUT_FILE = args.out || path.join(__dirname, "thumbs.json");

/* ---------- download com fallback de proxy ---------- */
async function baixar(url) {
  const tentativas = [url];
  if (String(url).startsWith("https://"))
    tentativas.push("https://images.weserv.nl/?url=" + url.slice("https://".length) + "&w=600");
  let ultimoErro = null;
  for (const u of tentativas) {
    try {
      const resp = await fetch(u, { headers: { "User-Agent": USER_AGENT, "Accept": "image/*" },
                                    redirect: "follow", signal: AbortSignal.timeout(20000) });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const buf = Buffer.from(await resp.arrayBuffer());
      if (buf.length < 500) throw new Error("arquivo pequeno demais (" + buf.length + " bytes)");
      return buf;
    } catch (e) { ultimoErro = e; }
  }
  throw ultimoErro;
}

/* reduz até caber na meta de peso por foto */
async function miniatura(buf) {
  const passos = [
    { px: THUMB_MAX_PX, q: THUMB_QUALITY },
    { px: THUMB_MAX_PX, q: 58 },
    { px: 200, q: 55 },
    { px: 170, q: 48 },
    { px: 140, q: 42 },
  ];
  let menor = null;
  for (const passo of passos) {
    const jpg = await sharp(buf)
      .rotate()
      .resize({ width: passo.px, height: passo.px, fit: "inside", withoutEnlargement: true })
      .flatten({ background: "#ffffff" })
      .jpeg({ quality: passo.q, mozjpeg: true })
      .toBuffer();
    if (!menor || jpg.length < menor.length) menor = jpg;
    if (jpg.length <= THUMB_MAX_KB * 1024) return jpg;
  }
  return menor;
}

/* ---------- principal ---------- */
(async () => {
  const dateStr = args.date || todayBRT(); // workflow das 11h pre-monta a edicao que vale a partir das 12h de hoje
  const bruto = JSON.parse(fs.readFileSync(PRODUCTS_FILE, "utf8"));
  const products = Array.isArray(bruto) ? bruto : (bruto.products || bruto.items || []);
  const { picked: doDia, descartados } = selecionarDetalhado(products, dateStr);
  if (descartados.length) {
    console.log("Descartados por preço \"de\" suspeito (old > " + MAX_OLD_RATIO +
                "x price ou desconto > " + MAX_DISCOUNT_SUSPECT + "%):");
    descartados.forEach(p => console.log("  DESCARTADO " + p.id + "  " + String(p.name).slice(0, 52) +
      "  old=" + p.old + " price=" + p.price + " (" + desconto(p) + "%)"));
  }
  console.log("Mina do Garimpo — miniaturas de " + dateStr + " (" + doDia.length + " produtos)");

  const thumbs = {};
  const falhas = [];
  let totalBytes = 0;
  for (const p of doDia) {
    try {
      const original = await baixar(p.img);
      const jpg = await miniatura(original);
      thumbs[p.id] = "data:image/jpeg;base64," + jpg.toString("base64");
      totalBytes += jpg.length;
      console.log("  OK   " + (jpg.length / 1024).toFixed(1).padStart(5) + " KB  " +
                  desconto(p) + "%  " + p.store + "  " + String(p.name).slice(0, 52));
    } catch (e) {
      falhas.push({ id: p.id, name: p.name, store: p.store, erro: e.message });
      console.log("  FALHA " + p.store + "  " + String(p.name).slice(0, 52) + "  (" + e.message + ")");
    }
  }

  fs.writeFileSync(OUT_FILE, JSON.stringify(thumbs));
  const arquivoKB = fs.statSync(OUT_FILE).size / 1024;
  console.log("");
  console.log("Relatório: " + Object.keys(thumbs).length + " fotos OK, " + falhas.length +
              " falhas, " + descartados.length + " descartados por preço suspeito.");
  if (falhas.length) console.log("Sem foto (usam fallback no jogo): " + falhas.map(f => f.id).join(", "));
  console.log("Peso das fotos: " + (totalBytes / 1024).toFixed(1) + " KB | thumbs.json: " +
              arquivoKB.toFixed(1) + " KB (meta: até " + TOTAL_MAX_KB + " KB)");
  console.log("Gravado em " + OUT_FILE);
})().catch(e => { console.error(e); process.exit(1); });
