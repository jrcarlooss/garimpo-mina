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

const destinoJson = path.join(OUTDIR, "produtos.json");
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
const destinoHtml = path.join(OUTDIR, "catalogo", "index.html");
fs.mkdirSync(path.dirname(destinoHtml), { recursive: true });
fs.writeFileSync(destinoHtml, '<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">' +
  '<title>Explorar ofertas — Mina do Garimpo</title>' +
  '<link rel="canonical" href="https://minadogarimpo.com.br/#explorar">' +
  '<meta http-equiv="refresh" content="0;url=https://minadogarimpo.com.br/#explorar">' +
  "<script>location.replace('https://minadogarimpo.com.br/#explorar'+location.search);</script>" +
  '</head><body><p>As ofertas agora ficam em <a href="https://minadogarimpo.com.br/#explorar">Explorar ofertas</a>.</p></body></html>\n');
const comFoto = produtos.filter(p => String(p.img).startsWith("http")).length;
console.log("Explorar ofertas gerado: " + produtos.length + " produtos (" + comFoto + " com foto real), " +
            lendariosFora + " lendário(s) excluído(s). Atualizado em " + HOJE + ".");
console.log("Gravado em " + destinoJson + " e redirect em " + destinoHtml);
