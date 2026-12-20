"""Build docs/index.html: python build.py [--fetch]"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

def main():
    if "--fetch" in sys.argv:
        import fetch
        fetch.main()
    import analysis
    payload = analysis.build_payload()
    html = (ROOT / "src" / "template.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html.replace("__DATA__", data), encoding="utf-8")
    m = payload["meta"]
    print(f"built {out}  ({m['districts']} districts, population {m['pop_year']}, income {m['income_year']}, name match {m['match_rate']:.0%})")

if __name__ == "__main__":
    main()
