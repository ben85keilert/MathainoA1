"""Tests für tools/android_sicherung_aus.py (Manifest des Flutter-Projekts)."""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import android_sicherung_aus as sa  # noqa: E402

A = "{http://schemas.android.com/apk/res/android}"

# Ausschnitt aus der Vorlage von flet-cli 0.85.3
MANIFEST = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <application
        android:label="Mathaino - Griechisch A1"
        android:name="${applicationName}"
        android:icon="@mipmap/ic_launcher">
        <activity android:name=".MainActivity" android:exported="true">
        </activity>
    </application>
</manifest>
"""


def app_attrs(text):
    return ET.fromstring(text).find("application").attrib


def test_setzt_beide_angaben_und_laesst_den_rest():
    out = sa.patch_manifest(MANIFEST)
    attrs = app_attrs(out)
    assert attrs[A + "allowBackup"] == "false"
    assert attrs[A + "dataExtractionRules"] == "@xml/data_extraction_rules"
    assert attrs[A + "label"] == "Mathaino - Griechisch A1"
    assert attrs[A + "icon"] == "@mipmap/ic_launcher"
    assert 'android:name=".MainActivity"' in out


def test_zweimal_anwenden_aendert_nichts_mehr():
    once = sa.patch_manifest(MANIFEST)
    assert sa.patch_manifest(once) == once


def test_widerspruechlicher_wert_bricht_ab():
    text = MANIFEST.replace("<application", '<application android:allowBackup="true"')
    with pytest.raises(sa.Fehler, match="allowBackup"):
        sa.patch_manifest(text)


def test_ohne_application_bricht_ab():
    with pytest.raises(sa.Fehler):
        sa.patch_manifest("<manifest></manifest>")


def test_regeln_schliessen_cloud_und_geraetewechsel_aus(tmp_path):
    main = tmp_path / "android" / "app" / "src" / "main"
    main.mkdir(parents=True)
    (main / "AndroidManifest.xml").write_text(MANIFEST, encoding="utf-8")
    sa.apply(tmp_path)
    rules = ET.parse(main / "res" / "xml" / "data_extraction_rules.xml").getroot()
    for mode in ("cloud-backup", "device-transfer"):
        section = rules.find(mode)
        assert section is not None, mode
        assert section.findall("include") == []
        excluded = {(e.get("domain"), e.get("path")) for e in section.findall("exclude")}
        assert ("root", ".") in excluded and ("sharedpref", ".") in excluded
    assert app_attrs((main / "AndroidManifest.xml").read_text())[A + "allowBackup"] == "false"


def test_fehlendes_projekt_meldet_sich(tmp_path):
    with pytest.raises(sa.Fehler, match="flet build"):
        sa.apply(tmp_path)
