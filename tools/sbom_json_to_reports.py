#!/usr/bin/env python3

# Created by Gemini Hydrogen
# Adapted by group3

import html
import json
import sys
from datetime import datetime


def tex_escape(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def extract_licenses(comp: dict) -> str:
    lics = []
    for entry in comp.get("licenses", []):
        lic = entry.get("license", {})
        name = lic.get("id") or lic.get("name")
        if name:
            lics.append(name)
    return ", ".join(lics) if lics else "-"


sbom_json_path = sys.argv[1]
html_out_path = sys.argv[2]
tex_out_path = sys.argv[3]

with open(sbom_json_path, encoding="utf-8") as f:
    data = json.load(f)

meta = data.get("metadata", {})
tools_info = meta.get("tools", {})
tool_name = "Syft"
if isinstance(tools_info, dict) and tools_info.get("components"):
    t = tools_info["components"][0]
    tool_name = f"{t.get('name', 'Syft')} {t.get('version', '')}".strip()

components = data.get("components", [])
# Alphabetisch nach Name sortieren
components.sort(key=lambda c: (c.get("name") or "").lower())
timestamp = datetime.now().strftime("%d.%m.%Y %H:%M")

# 1. HTML-Report generieren
html_rows = []
for c in components:
    name = html.escape(c.get("name", "-"))
    version = html.escape(c.get("version", "-"))
    ctype = html.escape(c.get("type", "-"))
    lic = html.escape(extract_licenses(c))
    purl = html.escape(c.get("purl", "-"))
    html_rows.append(
        f"<tr><td><strong>{name}</strong><br><small style='color:#666'>{purl}</small></td>"
        f"<td>{version}</td><td>{ctype}</td><td>{lic}</td></tr>"
    )

with open(html_out_path, "w", encoding="utf-8") as f:
    f.write(f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="UTF-8">
  <title>SBOM Report — SSM-Demonstrator</title>
  <style>
    body {{ font-family: sans-serif; max-width: 960px; margin: 2.5rem auto; padding: 0 1rem; line-height: 1.5; color: #222; }}
    .meta {{ background: #f5f7fa; border: 1px solid #ddd; padding: 1rem 1.25rem; border-radius: 6px; margin-bottom: 1.5rem; }}
    .meta a {{ display: inline-block; margin-top: 0.5rem; padding: 0.4rem 0.8rem; background: #2b5b84; color: #fff; text-decoration: none; border-radius: 4px; font-size: 0.9rem; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; }}
    th, td {{ border: 1px solid #ddd; padding: 0.6rem 0.75rem; text-align: left; vertical-align: top; }}
    th {{ background: #2b5b84; color: #fff; }}
    tr:nth-child(even) {{ background: #fafafa; }}
  </style>
</head>
<body>
  <h1>Software Bill of Materials (SBOM)</h1>
  <div class="meta">
    <div><strong>Projekt:</strong> Geschwindigkeitsabhängiges Schutzsystem (SSM-Demonstrator)</div>
    <div><strong>Standard:</strong> CycloneDX {html.escape(data.get('specVersion', '1.5'))} | <strong>Generator:</strong> {html.escape(tool_name)}</div>
    <div><strong>Erstellt am:</strong> {timestamp} | <strong>Erfasste Komponenten:</strong> {len(components)}</div>
    <a href="../sbom.cdx.json">Rohdaten herunterladen (CycloneDX JSON)</a>
  </div>
  <table>
    <thead>
      <tr><th>Komponente / PURL</th><th>Version</th><th>Typ</th><th>Lizenz</th></tr>
    </thead>
    <tbody>
      {"".join(html_rows) if html_rows else '<tr><td colspan="4">Keine externen Komponenten erkannt.</td></tr>'}
    </tbody>
  </table>
</body>
</html>""")

# 2. LaTeX-Fragment für PDF generieren
with open(tex_out_path, "w", encoding="utf-8") as f:
    f.write(f"\\textbf{{Generator:}} {tex_escape(tool_name)} (CycloneDX {tex_escape(data.get('specVersion', '1.5'))}) \\\\\n")
    f.write(f"\\textbf{{Erstellungszeitpunkt:}} {timestamp} \\\\\n")
    f.write(f"\\textbf{{Erfasste Komponenten:}} {len(components)}\n\n")

    if not components:
        f.write("\\subsection*{Ergebnis}\n")
        f.write("Es wurden keine externen Drittanbieter-Komponenten im analysierten Umfang erkannt.\n")
        sys.exit(0)

    f.write("\\subsection*{Komponentenübersicht}\n")
    f.write("\\small\n")
    f.write("\\begin{longtable}{>{\\raggedright\\arraybackslash}p{4.8cm} >{\\raggedright\\arraybackslash}p{2.4cm} >{\\raggedright\\arraybackslash}p{2.2cm} >{\\raggedright\\arraybackslash}p{5.2cm}}\n")
    f.write("\\toprule\n")
    f.write("\\textbf{Komponente} & \\textbf{Version} & \\textbf{Typ} & \\textbf{Lizenz} \\\\\n")
    f.write("\\midrule\n")
    f.write("\\endhead\n")
    f.write("\\bottomrule\n")
    f.write("\\endfoot\n")

    for c in components:
        name = tex_escape(c.get("name", "-"))
        version = tex_escape(c.get("version", "-"))
        ctype = tex_escape(c.get("type", "-"))
        lic = tex_escape(extract_licenses(c))
        f.write(f"\\texttt{{\\seqsplit{{{name}}}}} & \\texttt{{{version}}} & {ctype} & {lic} \\\\\n")

    f.write("\\end{longtable}\n")
    f.write("\\normalsize\n")
