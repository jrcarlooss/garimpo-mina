#!/usr/bin/env node
"use strict";
/* =====================================================================
   montar_jogo.js — Mina do Garimpo
   Lê jogo.template.html, substitui os marcadores THUMBS e
   PRODUTOS_DO_DIA (comentários no template) pelo conteúdo do
   thumbs.json e pelos 20 produtos do dia (mesma seleção do robô
   de WhatsApp, via selecao.js)
   e grava docs/mina/index.html (publicado no GitHub Pages).
   Se thumbs.json tiver menos de 15 fotos, falha com mensagem clara,
   para o jogo não ir ao ar quebrado.

   Uso:
     node montar_jogo.js [--date=AAAA-MM-DD] [--products=caminho/products.json]
   ===================================================================== */
const fs = require("fs");
const path = require("path");
const { todayBRT, selecionarJogo } = require("./selecao");

const MIN_FOTOS = 15;   // mínimo de miniaturas para publicar

const args = {};
process.argv.slice(2).forEach(a => {
  const m = a.match(/^--([^=]+)=(.*)$/);
  if (m) args[m[1]] = m[2];
});
function achar(arquivo, candidatos) {
  if (args[arquivo]) return args[arquivo];
  return candidatos.find(c => fs.existsSync(c)) || candidatos[0];
}
const TEMPLATE = achar("template", [path.join(__dirname, "jogo.template.html")]);
const THUMBS_FILE = achar("thumbs", [path.join(__dirname, "thumbs.json")]);
const PRODUCTS_FILE = achar("products", [
  path.join(__dirname, "products.json"),
  path.join(__dirname, "..", "garimpo-whatsapp-bot", "products.json"),
  path.join(__dirname, "..", "..", "garimpo-whatsapp-bot", "products.json"),
]);
const OUT_FILE = args.out || path.join(__dirname, "docs", "mina", "index.html");
const dateStr = args.date || todayBRT(); // workflow das 11h pre-monta a edicao que vale a partir das 12h de hoje

function falhar(msg) {
  console.error("ERRO ao montar o jogo: " + msg);
  process.exit(1);
}

if (!fs.existsSync(TEMPLATE)) falhar("jogo.template.html não encontrado em " + TEMPLATE);
if (!fs.existsSync(THUMBS_FILE)) falhar("thumbs.json não encontrado. Rode antes: node gerar_miniaturas.js");
if (!fs.existsSync(PRODUCTS_FILE)) falhar("products.json não encontrado em " + PRODUCTS_FILE);

const thumbs = JSON.parse(fs.readFileSync(THUMBS_FILE, "utf8"));
const qtdFotos = Object.keys(thumbs).length;
if (qtdFotos < MIN_FOTOS)
  falhar("thumbs.json tem só " + qtdFotos + " fotos (mínimo " + MIN_FOTOS +
         "). Jogo NÃO publicado para não ir ao ar quebrado. Verifique o gerar_miniaturas.js.");

const bruto = JSON.parse(fs.readFileSync(PRODUCTS_FILE, "utf8"));
const products = Array.isArray(bruto) ? bruto : (bruto.products || bruto.items || []);
const { picked, descartados } = selecionarJogo(products, dateStr);
/* sem o campo img: nenhuma URL de imagem externa vai para o HTML */
const produtosDoDia = picked.map(p => ({
  id: p.id, name: p.name, price: p.price, old: p.old,
  url: p.url, store: p.store, affiliate: p.affiliate,
}));
const semFoto = produtosDoDia.filter(p => !thumbs[p.id]);

let html = fs.readFileSync(TEMPLATE, "utf8");
if (!html.includes("/*THUMBS*/")) falhar("marcador /*THUMBS*/ não encontrado no template");
if (!html.includes("/*PRODUTOS_DO_DIA*/")) falhar("marcador /*PRODUTOS_DO_DIA*/ não encontrado no template");
html = html.replace("/*THUMBS*/", JSON.stringify(thumbs))
           .replace("/*PRODUTOS_DO_DIA*/", JSON.stringify(produtosDoDia))
           .replace("/*DATA_DO_JOGO*/", JSON.stringify(dateStr));

fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true });
fs.writeFileSync(OUT_FILE, html);
console.log("Jogo montado para " + dateStr + ": " + produtosDoDia.length + " produtos, " +
            qtdFotos + " miniaturas embutidas, " + descartados.length +
            " descartados por preço suspeito" +
            (semFoto.length ? ", sem foto (fallback): " + semFoto.map(p => p.id).join(", ") : "") +
            ".");
console.log("Gravado em " + OUT_FILE + " (" + (html.length / 1024).toFixed(1) + " KB)");
