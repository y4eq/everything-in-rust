# UI parity protocol

The target is the original's screen, not a good-looking screen. Work from measurements and captures.

## 1. Extract
```bash
find original -path '*/node_modules' -prune -o -type f \
  \( -iname '*.css' -o -iname '*.html' -o -iname '*.svg' -o -iname '*.png' -o -iname '*.ico' \
     -o -iname '*.woff*' -o -iname '*.ttf' -o -iname '*.otf' -o -iname '*.glsl' -o -iname '*.frag' \
     -o -iname '*.vert' -o -iname '*.wgsl' -o -iname '*.mp3' -o -iname '*.wav' \) -print
grep -rhoE "#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|font-family:[^;]+" original --include=*.css --exclude-dir=node_modules | sort | uniq -c | sort -rn
```
Also look for: fonts and icons loaded from a CDN, inline SVG inside JS, canvas drawing code, CSS built at run time.

Qt: `.ui`, `.qss`, `.qrc`. Tkinter/wx: colors, fonts, paddings and geometry calls in code. Win32: `.rc` resources. A shipped binary: resources can be read with 7-Zip.

## 2. Choose the renderer by fidelity
| Original UI | Port |
|---|---|
| HTML/CSS (Electron, web) | **Tauri with the same files.** Never redraw HTML in egui or iced |
| Qt, GTK, Win32, Tkinter | Slint, iced or egui with custom style; or Tauri if the user accepts a webview. Ask |
| Canvas/WebGL inside a page | keep it in the webview unless the user wants it native |
| OpenGL/DirectX custom renderer | `wgpu`; translate shaders, compare frames |

Default native widgets look generic. If you rebuild a UI natively, first write a token table (colors, font, sizes, spacing, radius, shadows, durations) taken from the source, and use only those values. Embed the original fonts and icons with `include_bytes!`.

## 3. Capture the same states on both
List the states in `PORT_PLAN.md`: each screen, plus empty, loading, error, filled, long text, hover, focus, disabled, open menu, open modal, dark/light, minimum and default window size.

Both captures need the same data, size, scale factor (100%), theme and language.

Electron and Tauri on Windows expose the same debugging protocol:
```powershell
# original
.\MyApp.exe --remote-debugging-port=9222
# port (WebView2)
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9223"; .\myapp.exe
```
```js
// capture.mjs  (npm i -D playwright)  node capture.mjs 9222 parity/ui/original home
import { chromium } from "playwright";
const [port, dir, state] = process.argv.slice(2);
const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
const page = browser.contexts()[0].pages()[0];
await page.screenshot({ path: `${dir}/${state}.png`, animations: "disabled" });
process.exit(0);
```
Page captures leave out the title bar, window shadow, Mica/Acrylic, tray and native menus. Capture those with OS screenshots (Win+Shift+S) and compare by eye. Native ports: OS screenshots of the client area.

## 4. Compare
```bash
python3 <skill>/scripts/visual_diff.py parity/ui/original parity/ui/port --out parity/ui/diff
```
Needs Pillow. It fails on a missing capture, a size mismatch or changed pixels above the limit. The limit is 0 by default. Text antialiasing between two engines can need a small limit: set it once, with the reason, before comparing. Never raise it to pass a screen.

Then **open the images**. A small percentage can be a missing icon.

For layout without screenshots, dump and compare element boxes on both:
```js
JSON.stringify([...document.querySelectorAll("[id], button, input, h1, h2, nav, aside")].map((e) => {
  const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  return [e.tagName, e.id, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), s.fontFamily, s.fontSize, s.color];
}));
```

## 5. Behavior that screenshots miss
Keyboard shortcuts and tab order, Enter/Esc in dialogs, scrolling, drag and drop, selection and copy, animations and timing, window drag/resize/maximize/snap, close to tray, remembered position, multi-monitor, DPI at 150%.

## 6. If you cannot see the screen
Say so. Ship `capture.mjs`, the state list and the diff command, ask the user for the captures, and leave those boxes unchecked.
