"use strict";
/* =====================================================================
   selecao.js — seleção compartilhada dos 20 produtos do dia.
   Usado pelo robô de WhatsApp (send.js), pelo gerar_miniaturas.js e
   pelo montar_jogo.js, para o jogo e o grupo mostrarem os MESMOS 20.
   ===================================================================== */

/* ---------- constantes ---------- */
const TOTAL = 20;                 // produtos por dia
const POOL_SIZE = 100;            // janela gira entre os 100 melhores
const MIN_DISCOUNT = 15;          // desconto mínimo (%) para entrar
const MAX_DISCOUNT_SUSPECT = 70;  // desconto acima disso é suspeito
const MAX_OLD_RATIO = 3;          // preço "de" maior que 3x o atual é suspeito

function desconto(p) {
  return (p.old && p.price && p.old > p.price) ? Math.round((1 - p.price / p.old) * 100) : 0;
}
/* Preço "de" suspeito: old > 3x price ou desconto acima de 70%. */
function suspeito(p) {
  return (p.old && p.price && p.old > MAX_OLD_RATIO * p.price) ||
         desconto(p) > MAX_DISCOUNT_SUSPECT;
}
/* Data de hoje em Brasília (America/Sao_Paulo), AAAA-MM-DD. */
function todayBRT() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });
}
/* Data vigente da mina: Brasília, reinicia todo dia às 12h. */
function dataDaMina() {
  const partes = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23" })
    .formatToParts(new Date()).reduce((a, p) => (a[p.type] = p.value, a), {});
  let d = new Date(Date.UTC(+partes.year, +partes.month - 1, +partes.day));
  if (+partes.hour < 12) d = new Date(d.getTime() - 86400000);
  return d.toISOString().slice(0, 10);
}
/* Prioridade definida pelo Carlos (2026-12-16; SHEIN em 2o lugar em
   2026-12-21 17:34) para WhatsApp, Instagram e Pinterest:
   70% off ou acima fura a fila; depois Shopee, SHEIN, Mercado Livre,
   Magalu, Awin e Amazon. Produto SHEIN so entra com onelink de
   afiliado confirmado, preco e foto confirmados. Loja que barrar o
   acesso e pulada na coleta, sem tentar contornar o bloqueio. */
const LOJAS_AWIN = ["nike", "adidas", "puma", "reserva", "phyto", "mizuno",
  "lauri", "decathlon", "fossil", "monte carlo", "soldiers", "gigantec",
  "guess", "shark-ninja", "shark ninja", "animale", "cama in box", "gama",
  "leveros", "vivara"];
function prioridadeLoja(p) {
  if (desconto(p) >= 70) return 0;
  const loja = String(p.store || "").toLowerCase()
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  if (loja.includes("shopee")) return 1;
  if (loja.includes("shein")) return 2;
  if (loja.includes("mercado livre")) return 3;
  if (loja.includes("magalu") || loja.includes("magazine")) return 4;
  if (LOJAS_AWIN.some(nome => loja.includes(nome))) return 5;
  if (loja.includes("amazon")) return 6;
  return 7;
}
/* SHEIN sem onelink de afiliado confirmado, foto ou preco nao entra
   em selecao nenhuma, nem furando a fila com 70%+. */
function sheinConfirmada(p) {
  const loja = String(p.store || "").toLowerCase();
  if (!loja.includes("shein")) return true;
  return p.affiliate === true && p.price > 0 &&
    String(p.img || "").startsWith("http") &&
    /^https:\/\/onelink\.shein\.com\//i.test(String(p.url || ""));
}
function compararPrioridade(a, b) {
  const r = prioridadeLoja(a) - prioridadeLoja(b);
  if (r !== 0) return r;
  if (a.affiliate !== b.affiliate) return a.affiliate ? -1 : 1;
  const d = desconto(b) - desconto(a);
  return d !== 0 ? d : a.price - b.price;
}
function normalizar(p) {
  const num = v => { const n = parseFloat(String(v).replace(",", ".")); return isNaN(n) ? null : n; };
  return { id: p.id, name: p.name, price: num(p.price), old: num(p.old),
           img: p.img, url: p.url, store: p.store, cat: p.cat,
           affiliate: p.affiliate === true || String(p.affiliate) === "True" };
}

/* Escolhe os 20 do dia: afiliados primeiro, maior desconto, menor preço;
   gira uma janela de 20 dentro dos 100 melhores, mudando todo dia
   (semente pela data de Brasília). Produtos com desconto abaixo de
   MIN_DISCOUNT ou preço "de" suspeito só entram se faltarem produtos
   para completar 20. Retorna { picked, descartados } — descartados são
   os suspeitos que ficaram fora (para o relatório). */
function selecionarDetalhado(products, dateStr) {
  const elegiveis = products.map(normalizar)
    .filter(p => p.price > 0 && p.img && String(p.img).startsWith("http") && sheinConfirmada(p));
  elegiveis.sort(compararPrioridade);
  const pool = elegiveis.slice(0, POOL_SIZE);
  const epoch = Date.UTC(2026, 0, 1);
  const dayIndex = Math.floor((new Date(dateStr + "T12:00:00-03:00").getTime() - epoch) / 86400000);
  const start = ((dayIndex * TOTAL) % pool.length + pool.length) % pool.length;
  const janela = [];
  for (let i = 0; i < TOTAL; i++) janela.push(pool[(start + i) % pool.length]);

  const descartados = janela.filter(suspeito);
  const picked = janela.filter(p => !suspeito(p) && desconto(p) >= MIN_DISCOUNT);
  if (picked.length < TOTAL) {
    /* completa com os melhores fora da janela, respeitando as regras */
    const substitutos = pool
      .filter(p => !janela.includes(p) && !suspeito(p) && desconto(p) >= MIN_DISCOUNT)
      .sort(compararPrioridade);
    for (const s of substitutos) {
      if (picked.length >= TOTAL) break;
      picked.push(s);
    }
  }
  if (picked.length < TOTAL) {
    /* último recurso: completa com o que houver (inclusive suspeitos),
       para nunca entregar menos de 20 */
    const resto = pool.filter(p => !picked.includes(p))
                      .sort(compararPrioridade);
    for (const s of resto) {
      if (picked.length >= TOTAL) break;
      picked.push(s);
    }
  }
  return { picked: picked.slice(0, TOTAL).sort(compararPrioridade), descartados };
}
function pickProducts(products, dateStr) {
  return selecionarDetalhado(products, dateStr).picked;
}

/* Seleção do JOGO (pedido do Carlos em 13/12/2026): 8 diamantes
   (60-69%), 8 ouros (45-59%) e 20 abaixo disso (prata/cobre),
   total 36 tesouros, com rodízio diário dentro de cada faixa.
   Tesouro LENDÁRIO (acima do diamante): produto marcado lendario:true
   com desconto >= 70% confirmado pelo histórico de preços do caçador
   (não pelo "de" da loja); entra primeiro, fora da cota. O robô do
   WhatsApp continua com os 20 de selecionarDetalhado. */
const COTAS_JOGO = [ { min: 60, max: 69, qtd: 8 },
                     { min: 45, max: 59, qtd: 8 },
                     { min: 15, max: 44, qtd: 20 } ];
function selecionarJogo(products, dateStr) {
  const elegiveis = products.map(p => ({ ...normalizar(p), lendario: p.lendario === true }))
    .filter(p => p.price > 0 && p.img && String(p.img).startsWith("http") && sheinConfirmada(p));
  const epoch = Date.UTC(2026, 0, 1);
  const dayIndex = Math.floor((new Date(dateStr + "T12:00:00-03:00").getTime() - epoch) / 86400000);
  const ordenar = arr => arr.sort(compararPrioridade);
  const picked = [];
  const lendarios = ordenar(elegiveis.filter(p => p.lendario && desconto(p) >= 70));
  if (lendarios.length) picked.push(lendarios[0]);
  for (const cota of COTAS_JOGO) {
    const faixa = ordenar(elegiveis.filter(p => !suspeito(p) &&
      desconto(p) >= cota.min && desconto(p) <= cota.max && !picked.includes(p)));
    if (!faixa.length) continue;
    const start = ((dayIndex * cota.qtd) % faixa.length + faixa.length) % faixa.length;
    for (let i = 0; i < Math.min(cota.qtd, faixa.length); i++)
      picked.push(faixa[(start + i) % faixa.length]);
  }
  return { picked, descartados: [] };
}

module.exports = {
  TOTAL, POOL_SIZE, MIN_DISCOUNT, MAX_DISCOUNT_SUSPECT, MAX_OLD_RATIO,
  COTAS_JOGO, desconto, discount: desconto, suspeito, todayBRT, dataDaMina,
  normalizar, prioridadeLoja, sheinConfirmada, compararPrioridade, selecionarDetalhado, selecionarJogo, pickProducts,
};
