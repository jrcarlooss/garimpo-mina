#!/usr/bin/env node
"use strict";
/* gerar_catalogo.js — gera o catálogo (produtos.json + index.html com as
   primeiras 24 ofertas pré-renderizadas em HTML) a partir da MESMA fonte
   de dados do jogo e do robô (products.json, catálogo unificado).
   Regras: descarte de preço "de" suspeito (old > 3x price ou desconto
   > 70%) e EXCLUSÃO de tesouro lendário (lendario:true) — lendário nunca
   aparece no catálogo, no HTML pré-renderizado nem no produtos.json.
   Uso: node gerar_catalogo.js [--outdir=docs] [--template=catalogo.template.html] */
const fs = require("fs");
const path = require("path");
const { MIN_DISCOUNT, desconto, suspeito, normalizar, todayBRT } = require("./selecao");

const args = {};
process.argv.slice(2).forEach(a => {
  const m = a.match(/^--([^=]+)=(.*)$/);
  if (m) args[m[1]] = m[2];
});
const OUTDIR = args.outdir || path.join(__dirname, "docs");
const TEMPLATE = args.template || path.join(__dirname, "catalogo.template.html");
const HOJE = todayBRT();

const bruto = JSON.parse(fs.readFileSync(path.join(__dirname, "products.json"), "utf8"));
const items = Array.isArray(bruto) ? bruto : (bruto.products || bruto.items || []);
const lendariosFora = items.filter(p => p.lendario === true).length;
const produtos = items
  .filter(p => p.lendario !== true)
  .map(p => ({ ...normalizar(p), cat: p.cat || "", note: p.note || "" }))
  .filter(p => p.price > 0 && !suspeito(p))
  .sort((a, b) => desconto(b) - desconto(a) || a.price - b.price)
  .map(p => ({ id: p.id, name: p.name, price: p.price, old: p.old, img: p.img || "",
               url: p.url, store: p.store, cat: p.cat, note: p.note,
               affiliate: p.affiliate, desconto: desconto(p) }));

const destinoJson = path.join(OUTDIR, "catalogo", "produtos.json");
fs.mkdirSync(path.dirname(destinoJson), { recursive: true });
fs.writeFileSync(destinoJson, JSON.stringify({ atualizado_em: HOJE, total: produtos.length, produtos }));

function ordemDaTela(lista) {
  const porLoja = {};
  lista.filter(p => p.desconto >= MIN_DISCOUNT)
    .slice().sort((a, b) => ((a.desconto >= 60) - (b.desconto >= 60)) ||
                            b.desconto - a.desconto || a.price - b.price)
    .forEach(p => { (porLoja[p.store] = porLoja[p.store] || []).push(p); });
  const filas = Object.values(porLoja).sort((a, b) => b[0].desconto - a[0].desconto);
  const saida = [];
  let restam = true;
  while (restam) { restam = false;
    filas.forEach(f => { if (f.length) { saida.push(f.shift()); restam = true; } }); }
  return saida;
}
const esc = s => String(s == null ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");
const fmtBRL = n => "R$ " + Number(n).toFixed(2).replace(".", ",")
  .replace(/\B(?=(\d{3})+(?!\d))/g, ".");
function comUTM(url) {
  const [base, hash] = String(url).split("#");
  const sep = base.includes("?") ? "&" : "?";
  return base + sep + "utm_source=catalogo&utm_medium=site&utm_campaign=" + HOJE +
         (hash ? "#" + hash : "");
}
const primeiras = ordemDaTela(produtos).slice(0, 24);
const cardsHtml = primeiras.map((p, i) => {
  const cupom = /cupom/i.test(p.note || "");
  const foto = String(p.img).startsWith("http")
    ? '<img class="foto" src="' + esc(p.img) + '" alt="' + esc(p.name) +
      '" width="400" height="200" loading="' + (i < 2 ? "eager" : "lazy") +
      '" decoding="async" referrerpolicy="no-referrer">'
    : '<div class="fallback" style="background:#A855F7"><span class="inicial">' +
      esc((p.store || "?").trim().charAt(0).toUpperCase()) + '</span><span>' +
      esc(p.store || "Loja parceira") + "</span></div>";
  return '<article class="card"><div class="foto-wrap">' + foto + '</div><div class="corpo">' +
    '<div class="selos"><span class="selo-loja">' + esc(p.store || "Loja parceira") + "</span>" +
    (cupom ? '<span class="selo-cupom">🎟️ Tem cupom na loja</span>' : "") + "</div>" +
    '<h2 class="nome">' + esc(p.name) + "</h2>" +
    '<div class="preco-antigo">de ' + fmtBRL(p.old) + "</div>" +
    '<div class="preco-linha"><span class="preco-novo">por ' + fmtBRL(p.price) + "</span>" +
    '<span class="preco-off">-' + p.desconto + "%</span></div>" +
    '<a class="ver" href="' + esc(comUTM(p.url)) +
    '" target="_blank" rel="sponsored nofollow noopener">Ver oferta</a></div></article>';
}).join("\n");

const itemList = {
  "@type": "ItemList",
  "name": "Ofertas do Garimpo de Ofertas",
  "itemListElement": primeiras.map((p, i) => ({
    "@type": "ListItem", "position": i + 1, "name": p.name, "url": comUTM(p.url),
  })),
};

let html = fs.readFileSync(TEMPLATE, "utf8");
if (!html.includes("<!--OFERTAS_HTML-->")) throw new Error("marcador OFERTAS_HTML não encontrado no template do catálogo");
if (!html.includes("/*ITEMLIST_JSONLD*/")) throw new Error("marcador ITEMLIST_JSONLD não encontrado no template do catálogo");
html = html.replace("<!--OFERTAS_HTML-->", cardsHtml)
           .replace("/*ITEMLIST_JSONLD*/", JSON.stringify(itemList));
const destinoHtml = path.join(OUTDIR, "catalogo", "index.html");
fs.writeFileSync(destinoHtml, html);

const comFoto = produtos.filter(p => String(p.img).startsWith("http")).length;
console.log("Catálogo gerado: " + produtos.length + " produtos (" + comFoto + " com foto real), " +
            primeiras.length + " pré-renderizados em HTML, " + lendariosFora +
            " lendário(s) excluído(s). Atualizado em " + HOJE + ".");
console.log("Gravado em " + destinoJson + " e " + destinoHtml);
