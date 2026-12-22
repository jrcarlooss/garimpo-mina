#!/usr/bin/env node
"use strict";
/* gerar_seo.js — gera robots.txt e sitemap.xml no build diário.
   Sem UTM, sem parâmetros, sem preview. lastmod = data de Brasília.
   Uso: node gerar_seo.js [--outdir=docs] */
const fs = require("fs");
const path = require("path");
const { todayBRT } = require("./selecao");
const args = {};
process.argv.slice(2).forEach(a => {
  const m = a.match(/^--([^=]+)=(.*)$/);
  if (m) args[m[1]] = m[2];
});
const OUTDIR = args.outdir || path.join(__dirname, "docs");
const BASE = "https://minadogarimpo.com.br";
const PAGINAS = ["/", "/mina/", "/voce-sabia/", "/sobre/", "/privacidade/", "/contato/"];
try { const vs = path.join(OUTDIR, "voce-sabia"); fs.readdirSync(vs, {withFileTypes:true}).filter(d=>d.isDirectory()).forEach(d=>PAGINAS.push("/voce-sabia/"+d.name+"/")); } catch(e) {}
fs.mkdirSync(OUTDIR, { recursive: true });
fs.writeFileSync(path.join(OUTDIR, "robots.txt"),
  "User-agent: *\nAllow: /\n\nSitemap: " + BASE + "/sitemap.xml\n");
const hoje = todayBRT();
const urls = PAGINAS.map(p =>
  "  <url><loc>" + BASE + p + "</loc><lastmod>" + hoje + "</lastmod></url>").join("\n");
fs.writeFileSync(path.join(OUTDIR, "sitemap.xml"),
  '<?xml version="1.0" encoding="UTF-8"?>\n' +
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "\n</urlset>\n");
try { const b64 = fs.readFileSync(path.join(OUTDIR, "og-image.b64.txt"), "utf8"); fs.writeFileSync(path.join(OUTDIR, "og-image.jpg"), Buffer.from(b64, "base64")); } catch(e) { console.error("og-image nao gerada", e.message); }
console.log("robots.txt e sitemap.xml gerados em " + OUTDIR + " (lastmod " + hoje + ").");
