// Pasa cada slide-NN.html de una carpeta a JPG de 1080x1350.  Uso: node render.js CARPETA/
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

(async () => {
  const dir = path.resolve(process.argv[2]);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 } });
  for (const f of fs.readdirSync(dir).filter((f) => /^slide-\d+\.html$/.test(f)).sort()) {
    await page.goto("file://" + path.join(dir, f), { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(dir, f.replace(".html", ".jpg")), type: "jpeg", quality: 90 });
    console.log("ok", f);
  }
  await browser.close();
})();
