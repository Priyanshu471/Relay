// Node.js Playwright script for taking screenshots in E2B sandbox
const playwright = require("playwright");

async function takeScreenshot() {
  let browser;
  try {
    console.log("🚀 Launching Chromium browser...");
    browser = await playwright.chromium.launch({
      headless: true,
      args: ["--no-sandbox", "--disable-setuid-sandbox"],
    });

    console.log("📄 Creating new page...");
    const page = await browser.newPage();

    // Set viewport size
    await page.setViewportSize({ width: 1280, height: 720 });

    console.log("🌐 Navigating to http://localhost:3000...");
    await page.goto("http://localhost:3000", {
      waitUntil: "networkidle",
      timeout: 30000,
    });

    // Wait a bit for any dynamic content
    await page.waitForTimeout(2000);

    console.log("📸 Taking screenshot...");
    await page.screenshot({
      path: "preview.png",
      fullPage: false,
    });

    console.log("✅ Screenshot saved as preview.png");
  } catch (error) {
    console.error("❌ Error taking screenshot:", error.message);
    process.exit(1);
  } finally {
    if (browser) {
      await browser.close();
      console.log("🔒 Browser closed");
    }
  }
}

// Run the screenshot function
takeScreenshot()
  .then(() => {
    console.log("🎉 Screenshot process completed successfully");
    process.exit(0);
  })
  .catch((error) => {
    console.error("💥 Fatal error:", error);
    process.exit(1);
  });
