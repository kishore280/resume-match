"""Record the app with Playwright's screencast, then cut it with ffmpeg.

    python demo/make_demo.py --mock     record the local app with canned model replies
    python demo/make_demo.py            record the live site (needs a working model)
    python demo/make_demo.py --render   re-render the last recording (seconds)
"""

import argparse
import json
import math
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import docx
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).parent.parent
SITE = "https://kishore-resume.netlify.app"
API = "https://resume-match-api-k360.onrender.com"
OUT = Path(__file__).parent / "out"
RAW = OUT / "raw.webm"
MARKS = OUT / "marks.json"
FINAL = OUT / "resume-match-demo.mp4"
UPLOAD = OUT / "Priya_Raman_Resume.docx"
SIZE = {"width": 1280, "height": 720}
FPS = 60
SPEEDUP = 8

OVERLAY = """
(() => {
  const build = () => {
    if (document.getElementById('__cap')) return;
    const css = document.createElement('style');
    css.textContent = `
      #__cur{position:fixed;left:640px;top:380px;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;
        background:#c0321b;border:3px solid #fff;box-shadow:0 2px 8px #0006;pointer-events:none;z-index:2147483647}
      .__rip{position:fixed;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;border:3px solid #c0321b;
        pointer-events:none;z-index:2147483646;animation:__rip .6s ease-out forwards}
      @keyframes __rip{to{transform:scale(3.2);opacity:0}}
      #__cap{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);max-width:980px;padding:12px 24px;
        background:rgba(23,20,15,.93);color:#fbf8f0;font:600 21px/1.35 'Hanken Grotesk Variable',system-ui,sans-serif;
        border-radius:4px;opacity:0;transition:opacity .4s;pointer-events:none;z-index:2147483645;text-align:center}
      #__card{position:fixed;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;
        background:#f2ece0;color:#17140f;z-index:2147483644;text-align:center;opacity:0;pointer-events:none;transition:opacity .5s}
      #__card.on{opacity:1}
      #__card h1{margin:0;font:400 92px/1 'Instrument Serif',Georgia,serif}
      #__card p{margin:0;font:500 26px 'IBM Plex Mono',monospace;color:#6c6455}
      html{scroll-behavior:smooth}`;
    document.head.append(css);
    for (const id of ['__cur', '__cap', '__card']) {
      const el = document.createElement('div'); el.id = id; document.documentElement.append(el);
    }
    addEventListener('mousedown', e => {
      const r = document.createElement('div'); r.className = '__rip'; r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
      document.documentElement.append(r); setTimeout(() => r.remove(), 700);
    }, true);
    const ease = t => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    window.__move = (x, y, ms) => new Promise(done => {
      const c = document.getElementById('__cur');
      const x0 = c.offsetLeft, y0 = c.offsetTop, dx = x - x0, dy = y - y0;
      const cx = x0 + dx / 2 - dy * 0.18, cy = y0 + dy / 2 + dx * 0.18, start = performance.now();
      const step = now => {
        const t = Math.min(1, (now - start) / ms), e = ease(t), u = 1 - e;
        c.style.left = u * u * x0 + 2 * u * e * cx + e * e * x + 'px';
        c.style.top = u * u * y0 + 2 * u * e * cy + e * e * y + 'px';
        t < 1 ? requestAnimationFrame(step) : done();
      };
      requestAnimationFrame(step);
    });
    window.__type = (sel, text, cps) => new Promise(done => {
      const el = document.querySelector(sel), proto = Object.getPrototypeOf(el);
      const set = Object.getOwnPropertyDescriptor(proto, 'value').set;
      let i = 0, last = performance.now();
      const step = now => {
        const n = Math.max(1, Math.round(((now - last) / 1000) * cps)); last = now; i = Math.min(text.length, i + n);
        set.call(el, text.slice(0, i)); el.dispatchEvent(new Event('input', { bubbles: true })); el.scrollTop = el.scrollHeight;
        i < text.length ? requestAnimationFrame(step) : done();
      };
      requestAnimationFrame(step);
    });
    window.__cap = t => { const c = document.getElementById('__cap'); c.textContent = t || ''; c.style.opacity = t ? 1 : 0; };
    window.__card = (a, b) => {
      const c = document.getElementById('__card'); c.innerHTML = `<h1>${a}</h1><p>${b}</p>`; c.classList.add('on');
      document.getElementById('__cur').style.opacity = 0;
    };
    window.__cardOff = () => { document.getElementById('__card').classList.remove('on'); document.getElementById('__cur').style.opacity = 1; };
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', build); else build();
})();
"""


def wait_for_api(api: str, timeout_s: int = 120) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{api}/api/health", timeout=30) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(3)
    raise SystemExit("The API did not wake up in time.")


def warm_model(api: str, tries: int = 8) -> None:
    """Waits until one full score succeeds, so the recording does not start into a rate limit."""
    body = urllib.parse.urlencode(
        {
            "jd": (ROOT / "fixtures/jd_ai_engineer.txt").read_text(encoding="utf-8"),
            "resume_text": (ROOT / "fixtures/resume_strong_a.txt").read_text(encoding="utf-8"),
        }
    ).encode()
    for attempt in range(1, tries + 1):
        with urllib.request.urlopen(urllib.request.Request(f"{api}/api/score", data=body), timeout=240) as r:
            for raw in r:
                line = raw.decode("utf-8")
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:])
                if event["type"] == "report":
                    print(f"model ready on attempt {attempt}")
                    return
                if event["type"] == "error":
                    print(f"attempt {attempt}: {event['message']}")
        time.sleep(45)
    raise SystemExit("The model never answered. Try again later.")


def make_upload_file() -> None:
    document = docx.Document()
    for line in (ROOT / "fixtures/resume_strong_a.txt").read_text(encoding="utf-8").splitlines():
        document.add_paragraph(line)
    document.save(UPLOAD)


def glide(page: Page, selector: str) -> None:
    """Scrolls the target into view smoothly, then moves the cursor to it along an eased curve."""
    page.locator(selector).first.evaluate("el => el.scrollIntoView({behavior: 'smooth', block: 'center', inline: 'nearest'})")
    page.wait_for_timeout(750)
    box = page.locator(selector).first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pos = page.evaluate("() => { const c = document.getElementById('__cur'); return [c.offsetLeft, c.offsetTop]; }")
    ms = max(650, min(1500, 450 + math.dist(pos, (x, y)) * 0.9))
    page.evaluate("([x, y, ms]) => window.__move(x, y, ms)", [x, y, ms])
    page.wait_for_timeout(120)


def say(page: Page, text: str, hold: float) -> None:
    page.evaluate("t => window.__cap(t)", text)
    page.wait_for_timeout(int(hold * 1000))


def record(site: str, api: str, live_model: bool) -> dict:
    OUT.mkdir(exist_ok=True)
    wait_for_api(api)
    if live_model:
        warm_model(api)
    make_upload_file()
    jd = (ROOT / "fixtures/jd_ai_engineer.txt").read_text(encoding="utf-8")
    marks: dict = {"clicks": []}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport=SIZE)
        context.add_init_script(OVERLAY)
        page = context.new_page()
        page.goto(site)
        page.get_by_text("Fast model").wait_for(timeout=120_000)
        page.evaluate("window.__card('Resume match', 'Evidence-backed shortlisting. A person decides.')")
        page.wait_for_timeout(600)

        t0 = time.monotonic()
        now = lambda: round(time.monotonic() - t0, 2)
        page.screencast.start(path=str(RAW), fps=FPS, size=SIZE, quality=92)
        page.wait_for_timeout(2600)
        page.evaluate("window.__cardOff()")
        page.wait_for_timeout(900)

        say(page, "Paste a job description.", 0.4)
        glide(page, "textarea")
        page.locator("textarea").first.click()
        page.evaluate("([s, t, c]) => window.__type(s, t, c)", ["textarea", jd, 420])
        page.wait_for_timeout(900)

        say(page, "Upload a resume. PDF, DOCX or pasted text.", 0.3)
        glide(page, 'button[role="tab"]:has-text("Upload file")')
        page.get_by_role("tab", name="Upload file").click()
        page.wait_for_timeout(500)
        glide(page, ".drop")
        page.locator(".drop").click(force=True)
        page.set_input_files('input[type="file"]', str(UPLOAD))
        say(page, "This resume has a name, contact details, gender and date of birth.", 2.6)

        say(page, "Personal details are removed before any model sees the resume.", 0.6)
        glide(page, 'button:has-text("Score this resume")')
        marks["clicks"].append(now())
        page.get_by_role("button", name="Score this resume").click()
        say(page, "Live steps with timings. This part is sped up 8x.", 0.1)

        while True:
            page.wait_for_selector(".stamp, .failure", timeout=360_000)
            if not page.locator(".failure").count():
                break
            print("attempt failed:", page.locator(".failure-message").inner_text())
            if len(marks["clicks"]) >= 4:
                raise SystemExit("The run kept failing. Try again later.")
            page.wait_for_timeout(45_000)
            glide(page, ".retry")
            marks["clicks"].append(now())
            page.locator(".retry").click()
        marks["report"] = now()
        page.evaluate("window.scrollTo({top: 0})")
        say(page, "A score, a recommendation and a breakdown. The model never sets the number.", 4.4)

        glide(page, ".quote")
        say(page, "Every claim cites a quote. Click one to find it in the resume.", 0.8)
        page.locator(".quote").first.click()
        page.wait_for_timeout(2400)
        glide(page, ".quote >> nth=2")
        page.locator(".quote").nth(2).click()
        say(page, "Black bars are the personal details removed before the model saw it.", 3.8)

        glide(page, "details.process summary")
        page.locator("details.process summary").click()
        say(page, "What was removed, and how long each step took.", 3.6)

        page.locator(".questions").evaluate("el => el.scrollIntoView({behavior: 'smooth', block: 'center'})")
        say(page, "Interview questions aim at the gaps and the unclear claims.", 4.0)
        say(page, "", 0.3)
        page.evaluate("window.__card('kishore-resume.netlify.app', 'github.com/kishore280/resume-match')")
        page.wait_for_timeout(3600)
        marks["end"] = now()
        page.screencast.stop()
        context.close()
        browser.close()
    MARKS.write_text(json.dumps(marks))
    return marks


def render(marks: dict) -> None:
    first, last = marks["clicks"][0], marks["clicks"][-1]
    start, stop = last + 4.0, marks["report"] - 1.5
    fast = stop - start >= 6
    pieces = []
    graph = f"[0:v]trim=0:{first + 0.9},setpts=PTS-STARTPTS[p0];"
    pieces.append("[p0]")
    if last > first:
        graph += f"[0:v]trim={last + 0.9}:{start},setpts=PTS-STARTPTS[p1];"
        pieces.append("[p1]")
    else:
        graph = f"[0:v]trim=0:{start},setpts=PTS-STARTPTS[p0];"
    if fast:
        graph += f"[0:v]trim={start}:{stop},setpts=(PTS-STARTPTS)/{SPEEDUP}[p2];[0:v]trim={stop},setpts=PTS-STARTPTS[p3];"
        pieces += ["[p2]", "[p3]"]
    else:
        graph += f"[0:v]trim={start},setpts=PTS-STARTPTS[p2];"
        pieces.append("[p2]")
    graph += "".join(pieces) + f"concat=n={len(pieces)}:v=1:a=0,fps={FPS}[out]"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(RAW), "-filter_complex", graph, "-map", "[out]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(FINAL)],
        check=True,
    )
    sheet = OUT / "sheet.png"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(FINAL), "-vf", "fps=1/5,scale=480:-1,tile=4x4", "-frames:v", "1", str(sheet)],
        check=True,
    )
    length = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(FINAL)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    print(f"video: {FINAL} ({float(length):.0f} s)\ncontact sheet: {sheet}")


def start_mock() -> subprocess.Popen:
    server = subprocess.Popen([sys.executable, str(Path(__file__).parent / "mock_server.py")])
    wait_for_api("http://localhost:8010", timeout_s=60)
    return server


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true", help="re-render the last recording without recording again")
    ap.add_argument("--mock", action="store_true", help="record the local app with canned model replies, not the live site")
    args = ap.parse_args()
    if args.render:
        render(json.loads(MARKS.read_text()))
    elif args.mock:
        server = start_mock()
        try:
            render(record("http://localhost:8010", "http://localhost:8010", live_model=False))
        finally:
            server.terminate()
    else:
        render(record(SITE, API, live_model=True))
