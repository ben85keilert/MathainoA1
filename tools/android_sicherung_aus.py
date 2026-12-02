"""Schaltet die Android-Sicherung der App ab — im Flutter-Projekt, das
`flet build apk` unter build/flutter erzeugt.

Warum: Ohne Angabe sichert Android den App-Speicher (Lernstand, Listen,
Notizen, Einstellungen) ins Google-Konto und spielt ihn bei jeder
Neuinstallation zurück — auch nach „Speicher löschen“. Das widerspricht
der Datenschutzerklärung („Daten verlassen das Gerät zu keinem
Zeitpunkt“). Quelle: developer.android.com/identity/data/autobackup
(allowBackup: „The default value is true“).

Gesetzt werden zwei Dinge, weil eines allein nicht reicht:
- android:allowBackup="false" — Sicherung ins Google-Konto (bis Android 11
  sicher; ab Android 12 laut Doku nur auf manchen Geräten);
- android:dataExtractionRules — ab Android 12 die maßgebliche Angabe,
  schließt alles von Cloud-Sicherung und Gerätewechsel (D2D) aus. Laut
  Android-12-Verhaltensänderungen hält allowBackup="false" den
  Gerätewechsel nicht auf.

Flet 0.85 bietet dafür keinen Schalter (nur permission, feature,
meta_data, provider unter [tool.flet.android]). Darum baut der
Release-Workflow zweimal: Der erste Lauf erzeugt build/flutter, dieses
Skript ändert das Manifest, der zweite Lauf baut damit die APK. Flet
erzeugt das Projekt nur neu, wenn sich Vorlage oder Build-Optionen
ändern (HashStamp in flet_cli/commands/build_base.py) — bei gleichen
Optionen bleibt die Änderung stehen. Der Workflow prüft danach die
fertige APK.

Aufruf: python tools/android_sicherung_aus.py build/flutter
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RULES_NAME = "data_extraction_rules"

# Jeder Bereich einzeln, damit keine Lücke von der Deutung von „root“
# abhängt; "." = der ganze Bereich samt Unterordnern.
_DOMAINS = ("root", "file", "database", "sharedpref", "external")
_EXCLUDES = "\n".join(f'        <exclude domain="{d}" path="."/>' for d in _DOMAINS)
RULES_XML = f"""<?xml version="1.0" encoding="utf-8"?>
<!-- Erzeugt von tools/android_sicherung_aus.py: nichts sichern, nichts übertragen -->
<data-extraction-rules>
    <cloud-backup>
{_EXCLUDES}
    </cloud-backup>
    <device-transfer>
{_EXCLUDES}
    </device-transfer>
</data-extraction-rules>
"""

ATTRS = {
    "android:allowBackup": "false",
    "android:dataExtractionRules": f"@xml/{RULES_NAME}",
}


class Fehler(Exception):
    pass


def patch_manifest(text: str) -> str:
    """Setzt ATTRS im <application>-Tag; idempotent, bricht bei
    widersprüchlichen Werten ab statt sie zu überschreiben."""
    tags = list(re.finditer(r"<application\b[^>]*>", text))
    if len(tags) != 1:
        raise Fehler(f"<application> {len(tags)}-mal gefunden, erwartet 1")
    tag = tags[0].group(0)
    new_tag = tag
    for name, value in ATTRS.items():
        m = re.search(rf'{re.escape(name)}\s*=\s*"([^"]*)"', tag)
        if m:
            if m.group(1) != value:
                raise Fehler(f'{name}="{m.group(1)}" steht schon im Manifest, '
                             f'erwartet "{value}"')
            continue
        new_tag = re.sub(r"<application\b", f'<application\n        {name}="{value}"',
                         new_tag, count=1)
    return text[:tags[0].start()] + new_tag + text[tags[0].end():]


def apply(flutter_dir: Path) -> None:
    main = flutter_dir / "android" / "app" / "src" / "main"
    manifest = main / "AndroidManifest.xml"
    if not manifest.is_file():
        raise Fehler(f"{manifest} fehlt — erst `flet build apk` laufen lassen")
    manifest.write_text(patch_manifest(manifest.read_text(encoding="utf-8")),
                        encoding="utf-8")
    rules = main / "res" / "xml" / f"{RULES_NAME}.xml"
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text(RULES_XML, encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    try:
        apply(Path(argv[1]))
    except Fehler as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1
    print("Android-Sicherung abgeschaltet (allowBackup, dataExtractionRules)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
