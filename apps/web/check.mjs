import { chromium } from "playwright-core";
import { execFileSync } from "node:child_process";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(8000);
  await p.goto("http://127.0.0.1:3000");
  const buffer = execFileSync("ffmpeg", [
    "-v",
    "error",
    "-f",
    "lavfi",
    "-i",
    "testsrc2=s=320x180:d=3",
    "-c:v",
    "libx264",
    "-movflags",
    "frag_keyframe+empty_moov",
    "-f",
    "mp4",
    "-",
  ]);
  await p.fill("[name=title]", "Synthetic check");
  await p.setInputFiles("input[type=file]", {
    name: "test.mp4",
    mimeType: "video/mp4",
    buffer,
  });
  await p.check("input[type=checkbox]");
  await p.click("form button");
  await p.waitForSelector("video");
  await p.reload();
  await p.waitForSelector("video");
  await p.locator("video").evaluate((v) => (v.currentTime = 1));
  await p.waitForFunction(
    () =>
      document.querySelector("video").readyState >= 2 &&
      document.querySelector("video").currentTime >= 1,
  );
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await p.locator(".tools button").first().click();
  await p.fill("textarea", "Check contact");
  await click("Confirm");
  await click("Edit");
  await p.locator("fieldset select").first().selectOption("Attack");
  await click("Confirm");
  await p.locator(".link").filter({ hasText: "Attack" }).waitFor();
  await click("Undo");
  await p.locator(".link").filter({ hasText: "Serve" }).waitFor();
  await p.reload();
  for (let i = 0; i < 2; i++) {
    await click("Find motion · Rally suggestions");
    await p.getByText(/Scan complete/).waitFor();
  }
  if ((await p.locator(".link").filter({ hasText: "Rally" }).count()) !== 1)
    throw Error("Expected one motion window");
  await click("Match report ↗");
  const counts = await p.locator("tbody td").allTextContents();
  if (counts.join() !== "1,0,0,0,0,0") throw Error(counts.join());
  await p.getByText("Check contact", { exact: false }).waitFor();
  await p.click("summary");
  await p.fill("[name=match]", "test01");
  await p.fill("[name=venue]", "gym01");
  await p.selectOption("[name=split]", "validation");
  await p.check("[name=reviewed]");
  await click("Download JSON labels");
  if (await p.locator("[name=permission]").evaluate((el) => el.validity.valid))
    throw Error("Permission missing");
  await p.check("[name=permission]");
  const pending = p.waitForEvent("download");
  await click("Download JSON labels");
  const file = await pending;
  const raw = (await import("node:fs")).readFileSync(await file.path(), "utf8");
  const labels = JSON.parse(raw);
  if (
    labels.events.length !== 1 ||
    labels.events[0].kind !== "Serve" ||
    raw.includes("Check contact") ||
    !labels.trainingPermission
  )
    throw Error("Incorrect label export");
  const pdf = await p.pdf();
  if (pdf.length < 1000) throw Error("Empty report");
  await p.setViewportSize({ width: 375, height: 812 });
  if (await p.evaluate(() => document.body.scrollWidth > innerWidth))
    throw Error("Overflow");
  console.log("Playback, edits, undo, reload, evidence and PDF OK");
} finally {
  await browser.close();
}
