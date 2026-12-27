import {chromium} from "playwright-core";
import {execFileSync} from "node:child_process";
const browser = await chromium.launch({channel:"chrome",headless:true});
try {
 const p=await browser.newPage();
 p.setDefaultTimeout(8000);
 await p.goto("http://127.0.0.1:3000");
 const buffer=execFileSync("ffmpeg",["-v","error","-f","lavfi","-i","testsrc2=s=320x180:d=3","-c:v","libx264","-movflags","frag_keyframe+empty_moov","-f","mp4","-"]);
 await p.fill("[name=title]","Synthetic check");
 await p.setInputFiles("input[type=file]",{name:"test.mp4",mimeType:"video/mp4",buffer});
 await p.check("input[type=checkbox]");
 await p.click("form button");
 await p.waitForSelector("video");
 await p.reload();
 await p.waitForSelector("video");
 await p.locator("video").evaluate(v=>v.currentTime=1);
 await p.waitForFunction(()=>document.querySelector("video").readyState>=2 && document.querySelector("video").currentTime>=1);
 console.log("Playback OK");
} finally {await browser.close()}
