#!/usr/bin/env node
"use strict";
/* gerar_catalogo.js — gera o catálogo (produtos.json + index.html com as
   primeiras 24 ofertas pré-renderizadas em HTML) a partir da MESMA fonte
   de dados do jogo e do robô (products.json, catálogo unificado).
   Regras: descarte de preço "de" suspeito (old > 3x price ou desconto
   > 70%) e EXCLUSÃO de tesouro lendário (lendario:true) — lendário nunca
   aparece no catálogo, no HTML pré-renderizado nem no produtos.json.
   PRESERVAÇÃO (2026-12-21): Pet/Cozinha/Saúde (50 de cada) vivem só no
   docs/produtos.json commitado e NÃO estão em products.json. O gerador
   MESCLA o produtos.json existente (categorias ausentes da fonte ou itens
   com marcador *_item), sem duplicar por id/URL, e ABORTA sem gravar se
   Pet/Cozinha/Saúde caírem abaixo de 50/do existente ou o total regredir.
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
const gerados = items
  .filter(p => p.lendario !== true)
  .map(p => ({ ...p, ...normalizar(p), cat: p.cat || "", note: p.note || "" }))
  .filter(p => p.price > 0 && !suspeito(p))
  .sort((a, b) => desconto(b) - desconto(a) || a.price - b.price)
  .map(p => ({ id: p.id, name: p.name, price: p.price, old: p.old, img: p.img || "",
               url: p.url, store: p.store, cat: p.cat, note: p.note,
               affiliate: p.affiliate, desconto: desconto(p),
               ...(p.pet_item != null ? { pet_item: p.pet_item } : {}),
               ...(p.cozinha_item != null ? { cozinha_item: p.cozinha_item } : {}),
               ...(p.saude_item != null ? { saude_item: p.saude_item } : {}),
               ...(p.shein_item != null ? { shein_item: p.shein_item } : {}),
               ...(p.netshoes_item != null ? { netshoes_item: p.netshoes_item } : {}),
               ...(p.verified_at ? { verified_at: p.verified_at } : {}) }));

/* --- mescla com o produtos.json já commitado (nunca sobrescrever às cegas) --- */
const destinoJson = path.join(OUTDIR, "produtos.json");
let existentes = [];
if (fs.existsSync(destinoJson)) {
  const atual = JSON.parse(fs.readFileSync(destinoJson, "utf8"));
  existentes = Array.isArray(atual) ? atual : (atual.produtos || []);
}
const catsFonte = new Set(items.map(p => p.cat || ""));
const CATS_PRESERVAR = new Set(["pet", "cozinha", "saude"]);
const chaveUrl = u => String(u || "").split("#")[0]
  .replace(/([?&])utm_[^=&]+=[^&]*&?/g, "$1").replace(/[?&]$/, "").replace(/\/$/, "");
const idsVistos = new Set(), urlsVistas = new Set();
const produtos = [];
for (const p of gerados) {
  const id = String(p.id || ""), url = chaveUrl(p.url);
  if ((id && idsVistos.has(id)) || (url && urlsVistas.has(url))) continue;
  if (id) idsVistos.add(id); if (url) urlsVistas.add(url);
  produtos.push(p);
}
let preservados = 0;
for (const p of existentes) {
  const marcado = p.pet_item != null || p.cozinha_item != null || p.saude_item != null || p.shein_item != null || p.netshoes_item != null;
  if (!CATS_PRESERVAR.has(p.cat) && catsFonte.has(p.cat) && !marcado) continue;
  if (p.lendario === true || !(Number(p.price) > 0)) continue;
  const id = String(p.id || ""), url = chaveUrl(p.url);
  const urlCompartilhada = p.shein_item != null; // SHEIN: link da colecao, dedupe so por id
  if ((id && idsVistos.has(id)) || (!urlCompartilhada && url && urlsVistas.has(url))) continue;
  if (id) idsVistos.add(id); if (url && !urlCompartilhada) urlsVistas.add(url);
  produtos.push({ ...p, desconto: typeof p.desconto === "number" ? p.desconto : desconto(p) });
  preservados++;
}
/* --- guarda anti-regressão: falhar o workflow em vez de publicar menor --- */
const contar = lista => lista.reduce((c, p) => (c[p.cat] = (c[p.cat] || 0) + 1, c), {});
const antes = contar(existentes), depois = contar(produtos);
const problemas = [];
for (const cat of CATS_PRESERVAR) {
  const minimo = Math.max(50, antes[cat] || 0);
  if ((depois[cat] || 0) < minimo)
    problemas.push(cat + ": " + (depois[cat] || 0) + " < mínimo " + minimo);
}
const sheinAntes = existentes.filter(p => p.shein_item != null).length;
const sheinDepois = produtos.filter(p => p.shein_item != null).length;
if (sheinDepois < sheinAntes)
  problemas.push("shein: " + sheinDepois + " < existente " + sheinAntes);
const netshoesAntes = existentes.filter(p => p.netshoes_item != null).length;
const netshoesDepois = produtos.filter(p => p.netshoes_item != null).length;
if (netshoesDepois < netshoesAntes)
  problemas.push("netshoes: " + netshoesDepois + " < existente " + netshoesAntes);
if (existentes.length && produtos.length < existentes.length)
  problemas.push("total: " + produtos.length + " < existente " + existentes.length);
if (problemas.length) {
  console.error("ABORTADO sem gravar produtos.json — regressão detectada: " + problemas.join("; "));
  process.exit(1);
}
console.log("Mescla: " + gerados.length + " gerados + " + preservados +
            " preservados do produtos.json commitado = " + produtos.length +
            " (pet " + (depois.pet || 0) + ", cozinha " + (depois.cozinha || 0) +
            ", saude " + (depois.saude || 0) + ").");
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
