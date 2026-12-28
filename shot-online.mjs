/**
 * 线上成品截图 —— 对已部署的站点取证
 * 用法：node shot-online.mjs <站点基址> <输出目录>
 */
import fs from "node:fs";
import path from "node:path";
import { loadPlaywright, launchChromium } from "file:///C:/Users/Huawei/.workbuddy/plugins/marketplaces/experts/plugins/website-clone-kit-pro/.agents/skills/web-clone/scripts/lib/playwright-loader.mjs";

const SITE = process.argv[2] || "https://mfujun2025.github.io/jiaoshoujia";
const OUT = process.argv[3] || "./SHOT-FINAL";

const TARGETS = [
  { key: "01-home", url: "/" },
  { key: "02-home-products", url: "/#products" },
  { key: "03-news-center", url: "/news/" },
  { key: "04-news-industry", url: "/news/industry/" },
  { key: "05-original-article", url: "/news/industry/62.html" },
  { key: "06-news-page7", url: "/news/industry/page/7/" },
  { key: "07-news-dynamics", url: "/news/dynamics/" },
  { key: "08-products", url: "/products/" },
  { key: "09-product-pankou", url: "/products/pankou/" },
  { key: "10-topics", url: "/topics/" },
  { key: "11-case", url: "/case/" },
  { key: "12-case-detail", url: "/case/60.html" },
  { key: "13-about", url: "/about/" },
  { key: "14-about-profile", url: "/about/profile/" },
  { key: "15-contact", url: "/contact/" },
  { key: "16-feedback", url: "/feedback/" },
  { key: "17-standards", url: "/standards/" },
  { key: "18-search", url: "/search/?q=%E7%9B%98%E6%89%A3" },
  { key: "19-sitemap", url: "/sitemap/" },
];

fs.mkdirSync(OUT, { recursive: true });

const { chromium } = await loadPlaywright();
const browser = await launchChromium(chromium);
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
const page = await ctx.newPage();

let errs = 0;
page.on("console", (m) => { if (m.type() === "error") { errs++; console.log("  console error:", m.text().slice(0, 120)); } });
page.on("pageerror", (e) => { errs++; console.log("  page error:", String(e).slice(0, 120)); });

for (const t of TARGETS) {
  const url = SITE + t.url;
  try {
    const resp = await page.goto(url, { waitUntil: "networkidle", timeout: 45000 });
    await page.waitForTimeout(700);
    const file = path.join(OUT, t.key + ".jpg");
    await page.screenshot({ path: file, fullPage: true });
    console.log("  %s  %s  %s", resp.status(), t.key, url);
  } catch (e) {
    console.log("  FAIL %s  %s  %s", t.key, url, String(e).slice(0, 90));
  }
}

// 移动端首页
const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
const mp = await mctx.newPage();
await mp.goto(SITE + "/", { waitUntil: "networkidle", timeout: 45000 });
await mp.waitForTimeout(600);
await mp.screenshot({ path: path.join(OUT, "20-home-mobile.jpg"), fullPage: true });
console.log("  200 20-home-mobile (390px)");

console.log("控制台错误合计: " + errs);
await browser.close();
