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
    .filter(p => p.price > 0 && p.img && String(p.img).startsWith("http"));
  elegiveis.sort((a, b) => {
    if (a.affiliate !== b.affiliate) return a.affiliate ? -1 : 1;
    const d = desconto(b) - desconto(a);
    if (d !== 0) return d;
    return a.price - b.price;
  });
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
      .sort((a, b) => desconto(b) - desconto(a));
    for (const s of substitutos) {
      if (picked.length >= TOTAL) break;
      picked.push(s);
    }
  }
  if (picked.length < TOTAL) {
    /* último recurso: completa com o que houver (inclusive suspeitos),
       para nunca entregar menos de 20 */
    const resto = pool.filter(p => !picked.includes(p))
                      .sort((a, b) => desconto(b) - desconto(a));
    for (const s of resto) {
      if (picked.length >= TOTAL) break;
      picked.push(s);
    }
  }
  return { picked: picked.slice(0, TOTAL), descartados };
}
function pickProducts(products, dateStr) {
  return selecionarDetalhado(products, dateStr).picked;
}

module.exports = {
  TOTAL, POOL_SIZE, MIN_DISCOUNT, MAX_DISCOUNT_SUSPECT, MAX_OLD_RATIO,
  desconto, discount: desconto, suspeito, todayBRT, dataDaMina,
  normalizar, selecionarDetalhado, pickProducts,
};
