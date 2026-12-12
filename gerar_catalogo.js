#!/usr/bin/env node
"use strict";
/* gerar_catalogo.js — gera docs/catalogo/produtos.json a partir da MESMA
   fonte de dados do jogo e do robô (products.json, catálogo unificado).
   Regras iguais às do jogo: desconto mínimo de 15% e descarte de preço
   "de" suspeito (old > 3x price ou desconto > 70%). */
const fs = require("fs");
const path = require("path");
const { MIN_DISCOUNT, desconto, suspeito, normalizar, todayBRT } = require("./selecao");

const bruto = JSON.parse(fs.readFileSync(path.join(__dirname, "products.json"), "utf8"));
const items = Array.isArray(bruto) ? bruto : (bruto.products || bruto.items || []);
const produtos = items.map(p => ({ ...normalizar(p), cat: p.cat || "", note: p.note || "" }))
  .filter(p => p.price > 0 && !suspeito(p)) /* corte de 15% é o padrão da tela; "sem corte" mostra o resto */
  .sort((a, b) => desconto(b) - desconto(a) || a.price - b.price)
  .map(p => ({ id: p.id, name: p.name, price: p.price, old: p.old, img: p.img || "",
               url: p.url, store: p.store, cat: p.cat, note: p.note,
               affiliate: p.affiliate, desconto: desconto(p) }));
const saida = { atualizado_em: todayBRT(), total: produtos.length, produtos };
const destino = path.join(__dirname, "docs", "catalogo", "produtos.json");
fs.mkdirSync(path.dirname(destino), { recursive: true });
fs.writeFileSync(destino, JSON.stringify(saida));
const comFoto = produtos.filter(p => String(p.img).startsWith("http")).length;
console.log("Catálogo gerado: " + produtos.length + " produtos (desconto >= " + MIN_DISCOUNT +
            "%, sem preço suspeito), " + comFoto + " com foto real, " +
            (produtos.length - comFoto) + " com fallback. Atualizado em " + saida.atualizado_em + ".");
