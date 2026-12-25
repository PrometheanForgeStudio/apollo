import { chromium } from "@playwright/test";

const DESKTOP = { width: 1280, height: 800 };
const TABLET = { width: 768, height: 1024 };
const PHONE = { width: 375, height: 812 };

const SHOTS_DIR = "./site/assets/screenshots";

async function main() {
  const browser = await chromium.launch();

  const pages = [
    { name: "landing", url: "http://localhost:8422/" },
    { name: "dashboard", url: "http://localhost:8423/" },
    { name: "login", url: "http://localhost:8423/login/" },
    { name: "setup", url: "http://localhost:8423/setup/" },
    { name: "settings", url: "http://localhost:8423/settings/" },
  ];

  const viewports = [DESKTOP, TABLET, PHONE];

  for (const vp of viewports) {
    const label = vp === DESKTOP ? "desktop" : vp === TABLET ? "tablet" : "phone";
    const context = await browser.newContext({ viewport: vp });
    const page = await context.newPage();

    for (const p of pages) {
      await page.goto(p.url, { waitUntil: "networkidle" });
      await page.screenshot({
        path: `${SHOTS_DIR}/${label}-${p.name}.png`,
        fullPage: true,
      });
    }

    await context.close();
  }

  await browser.close();
  console.log("Screenshots saved to", SHOTS_DIR);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
