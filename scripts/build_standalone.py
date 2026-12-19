"""Build dist/accessua_standalone.html: one self-contained file with all CSS/JS inlined.

The standalone page runs from a USB stick or email attachment with no server
and no internet. It uses the offline fallback (bundled benchmarks, notes and
audits in localStorage) and connects to http://127.0.0.1:8000 when a local
backend is running.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
OUT = ROOT / "dist" / "accessua_standalone.html"


def inline(html: str) -> str:
    def css(match):
        text = (FRONTEND / match.group(1)).read_text(encoding="utf-8")
        return f"<style>\n{text}\n</style>"

    def js(match):
        text = (FRONTEND / match.group(1)).read_text(encoding="utf-8")
        # Prevent a literal closing tag inside the script from ending it early.
        text = text.replace("</script", "<\\/script")
        return f"<script>\n{text}\n</script>"

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', css, html)
    html = re.sub(r'<script src="([^"]+)"></script>', js, html)
    return html


def main() -> None:
    html = inline((FRONTEND / "index.html").read_text(encoding="utf-8"))
    leftovers = re.findall(r'(?:href|src)="(?!https?:|#|data:)([^"]+\.(?:css|js))"', html)
    if leftovers:
        raise SystemExit(f"Unresolved local assets: {leftovers}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
