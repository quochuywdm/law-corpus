"""Builds two tiny German laws in the gii-norm XML format and checks sections, groups, left-out notes, repealed norms, citations and URLs."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import de, fmt  # noqa: E402

TOC = """<?xml version="1.0" encoding="UTF-8" ?><!DOCTYPE items SYSTEM "http://www.gesetze-im-internet.de/dtd/1.0/gii-toc.dtd">
<items>
<item>
<title>Bürgerliches Gesetzbuch</title>
<link>http://www.gesetze-im-internet.de/bgb/xml.zip</link>
</item>
<item>
<title>Grundgesetz für die Bundesrepublik Deutschland</title>
<link>http://www.gesetze-im-internet.de/gg/xml.zip</link>
</item>
</items>"""

BGB = """<?xml version="1.0" encoding="UTF-8" ?><!DOCTYPE dokumente SYSTEM "http://www.gesetze-im-internet.de/dtd/1.01/gii-norm.dtd">
<dokumente builddate="20261120220010" doknr="BJNR001950896"><norm builddate="20261120220010" doknr="BJNR001950896"><metadaten><jurabk>BGB</jurabk><amtabk>BGB</amtabk><ausfertigung-datum manuell="ja">1896-08-18</ausfertigung-datum><fundstelle typ="amtlich"><periodikum>RGBl</periodikum><zitstelle>1896, 195</zitstelle></fundstelle><langue>Bürgerliches Gesetzbuch</langue><standangabe checked="ja"><standtyp>Stand</standtyp><standkommentar>zuletzt geändert durch Art. 6 G v. 23.7.2026 I Nr. 226</standkommentar></standangabe></metadaten><textdaten><text format="XML"><Content><P><noindex>Dieses Gesetz dient der Umsetzung folgender Richtlinien: <DL Font="normal" Type="arabic"><DT>1.</DT><DD Font="normal"><LA Size="normal">Richtlinie 76/207/EWG des Rates</LA></DD></DL></noindex></P></Content></text><fussnoten><Content><P><BR/> <pre xml:space="preserve">(+++ Textnachweis Geltung ab: 1.1.1980 +++)<BR/></pre></P></Content></fussnoten></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE262686360"><metadaten><jurabk>BGB</jurabk><enbez>Inhaltsübersicht</enbez></metadaten><textdaten><text format="XML"><TOC><Ident Class="S5">Buch 1<BR /><BR /></Ident><Title Align="auto" Class="S5">Allgemeiner Teil<BR /><BR /><BR /></Title></TOC></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNG000102377"><metadaten><jurabk>BGB</jurabk><gliederungseinheit><gliederungskennzahl>010</gliederungskennzahl><gliederungsbez>Buch 1</gliederungsbez><gliederungstitel>Allgemeiner Teil</gliederungstitel></gliederungseinheit></metadaten><textdaten><text format="XML"><Content><P /></Content></text><fussnoten /></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE000102377"><metadaten><jurabk>BGB</jurabk><enbez>§ 1</enbez><titel format="parat">Beginn der Rechtsfähigkeit</titel></metadaten><textdaten><text format="XML"><Content><P>Die Rechtsfähigkeit des Menschen beginnt mit der Vollendung der Geburt.</P></Content></text><fussnoten /></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE000301377"><metadaten><jurabk>BGB</jurabk><enbez>(XXXX) §§ 3 bis 6</enbez><titel format="XML">(weggefallen)</titel></metadaten><textdaten><text format="XML"><Content><P /></Content></text><fussnoten /></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE057302377"><metadaten><jurabk>BGB</jurabk><enbez>§ 573</enbez><titel format="parat">Ordentliche Kündigung des Vermieters</titel></metadaten><textdaten><text format="XML"><Content><P>(1) Der Vermieter kann nur kündigen, wenn er ein berechtigtes Interesse an der Beendigung des Mietverhältnisses hat.<FnR ID="F1_BJNR001950896BJNE057302377" /></P><P>(2) Ein berechtigtes Interesse liegt insbesondere vor, wenn <DL Font="normal" Type="arabic"><DT>1.</DT><DD Font="normal"><LA Size="normal">der Mieter seine Pflichten verletzt hat, <DL Type="alpha"><DT>a)</DT><DD Font="normal"><LA>schuldhaft oder</LA></DD><DT>b)</DT><DD Font="normal"><LA>nicht unerheblich,</LA></DD></DL></LA></DD><DT>2.</DT><DD Font="normal"><LA Size="normal">der Vermieter die Räume benötigt.</LA></DD></DL></P></Content><Footnotes><Footnote ID="F1_BJNR001950896BJNE057302377">Fußnote zum Inkrafttreten</Footnote></Footnotes></text><fussnoten><Content><P>(+++ § 573: Zur Anwendung vgl. Art. 229 +++)</P></Content></fussnoten></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE057402377"><metadaten><jurabk>BGB</jurabk><enbez>§ 573a</enbez><titel format="parat">Erleichterte Kündigung</titel></metadaten><textdaten><text format="XML"><Content><P><noindex><ABWFORMAT typ="A" /><kommentar typ="Fundstelle">(Fundstelle: BGBl. I 2001, 1149)</kommentar></noindex>Die Wohnfläche beträgt höchstens 50 m<SUP>2</SUP>.</P><P><table frame="none"><tgroup cols="2"><colspec colname="col1" /><colspec colname="col2" /><tbody><row><entry colname="col1">Stufe</entry><entry colname="col2">Frist</entry></row><row><entry colname="col1">1</entry><entry colname="col2">drei<BR />Monate</entry></row></tbody></tgroup></table></P></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE057502377"><metadaten><jurabk>BGB</jurabk><enbez>§ 575</enbez><titel format="XML">(weggefallen)</titel></metadaten><textdaten><text format="XML"><Content><P>-</P></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNG000202377"><metadaten><jurabk>BGB</jurabk><gliederungseinheit><gliederungskennzahl>020</gliederungskennzahl><gliederungsbez>Art II</gliederungsbez><gliederungstitel>Übergangsvorschriften</gliederungstitel></gliederungseinheit></metadaten><textdaten><text format="XML"><Content><P /></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE060002377"><metadaten><jurabk>BGB</jurabk><enbez>§ 600</enbez><titel format="parat">Übergang</titel></metadaten><textdaten><text format="XML"><Content><P>Altes Recht gilt fort.</P></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNG000302377"><metadaten><jurabk>BGB</jurabk><gliederungseinheit><gliederungskennzahl>030</gliederungskennzahl><gliederungsbez>Abschnitt 3</gliederungsbez><gliederungstitel>Schluss</gliederungstitel></gliederungseinheit></metadaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE070102377"><metadaten><jurabk>BGB</jurabk><enbez>§ 700</enbez></metadaten><textdaten><text format="XML"><Content><P>Erste Fassung.</P></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE070202377"><metadaten><jurabk>BGB</jurabk><enbez>§ 700</enbez></metadaten><textdaten><text format="XML"><Content><P>Zweite Fassung.</P></Content></text></textdaten></norm>
<norm builddate="20261120220010" doknr="BJNR001950896BJNE080002377"><metadaten><jurabk>BGB</jurabk><enbez>Anlage 1</enbez><titel format="parat">(zu § 1) Muster</titel></metadaten><textdaten><text format="XML"><Content><P>(Fundstelle: BGBl. 2024 I Nr. 125)</P><Title Align="auto">Mustersatzung</Title><P>Der Verein verfolgt „gemeinnützige“ Zwecke.</P></Content></text></textdaten></norm>
</dokumente>"""

GG = """<?xml version="1.0" encoding="UTF-8" ?><!DOCTYPE dokumente SYSTEM "http://www.gesetze-im-internet.de/dtd/1.01/gii-norm.dtd">
<dokumente builddate="20260506174650" doknr="BJNR000010949"><norm builddate="20260506174650" doknr="BJNR000010949"><metadaten><jurabk>GG</jurabk><ausfertigung-datum manuell="ja">1949-05-23</ausfertigung-datum><fundstelle typ="amtlich"><periodikum>BGBl</periodikum><zitstelle>1949, 1</zitstelle></fundstelle><langue>Grundgesetz für die Bundesrepublik Deutschland</langue></metadaten><textdaten><fussnoten><Content><P><BR/> <pre xml:space="preserve">(+++ Textnachweis Geltung ab: 14.12.1976 +++)<BR/></pre></P></Content></fussnoten></textdaten></norm>
<norm builddate="20260506174650" doknr="BJNR000010949BJNE001601305"><metadaten><jurabk>GG</jurabk><enbez>Präambel</enbez></metadaten><textdaten><text format="XML"><Content><P><SP>Im Bewußtsein seiner Verantwortung vor Gott und den Menschen,</SP><BR/><SP>hat sich das Deutsche Volk dieses Grundgesetz gegeben.</SP></P></Content></text><fussnoten/></textdaten></norm>
<norm builddate="20260506174650" doknr="BJNR000010949BJNG000100314"><metadaten><jurabk>GG</jurabk><gliederungseinheit><gliederungskennzahl>010</gliederungskennzahl><gliederungsbez>I.</gliederungsbez><gliederungstitel>Die Grundrechte</gliederungstitel></gliederungseinheit></metadaten><textdaten><text format="XML"><Content><P/></Content></text></textdaten></norm>
<norm builddate="20260506174650" doknr="BJNR000010949BJNE001700314"><metadaten><jurabk>GG</jurabk><enbez>Art 1</enbez></metadaten><textdaten><text format="XML"><Content><P>(1) Die Würde des Menschen ist unantastbar. Sie zu achten und zu schützen ist Verpflichtung aller staatlichen Gewalt.</P><P>(2) Das Deutsche Volk bekennt sich darum zu unverletzlichen und unveräußerlichen Menschenrechten.</P></Content></text><fussnoten/></textdaten></norm>
<norm builddate="20260506174650" doknr="BJNR000010949BJNE001901307"><metadaten><jurabk>GG</jurabk><enbez>Art 12a</enbez></metadaten><textdaten><text format="XML"><Content><P>(1) Männer können vom vollendeten achtzehnten Lebensjahr an verpflichtet werden.</P></Content></text></textdaten></norm>
</dokumente>"""


def write_zip(path, name, xml):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(name, xml.encode("utf-8"))


class German(unittest.TestCase):
    def test_build(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        (src / "xml").mkdir(parents=True)
        (src / "gii-toc.xml").write_text(TOC, encoding="utf-8")
        write_zip(src / "xml" / "bgb.zip", "BJNR001950896.xml", BGB)
        write_zip(src / "xml" / "gg.zip", "BJNR000010949.xml", GG)
        self.assertEqual(de.toc_entries(src / "gii-toc.xml"), [("bgb", "Bürgerliches Gesetzbuch"), ("gg", "Grundgesetz für die Bundesrepublik Deutschland")])
        manifest = de.build(src, out)
        self.assertEqual(manifest["documents"], 2)
        self.assertEqual(manifest["sections"], 10)
        self.assertEqual(manifest["repealed_or_empty_norms"], 2)

        bgb = (out / "bgb.md").read_text(encoding="utf-8")
        self.assertIn("# Bürgerliches Gesetzbuch", bgb)
        self.assertIn('abbreviation: "BGB"', bgb)
        self.assertIn("**Buch 1 Allgemeiner Teil**", bgb)
        self.assertIn("**Art II Übergangsvorschriften**", bgb)
        # The head norm's EU notes, the change notes and the table of contents are not law text.
        for absent in ("Richtlinie 76/207/EWG", "Textnachweis", "zuletzt geändert", "Inhaltsübersicht", "Fußnote", "Zur Anwendung", "Fundstelle", "weggefallen", "## § 575"):
            self.assertNotIn(absent, bgb)
        block = fmt.section_block(bgb, "573")
        self.assertIn("## § 573 — Ordentliche Kündigung des Vermieters", block)
        self.assertIn("\n(1) Der Vermieter kann nur kündigen, wenn er ein berechtigtes Interesse an der Beendigung des Mietverhältnisses hat.\n", block)
        self.assertIn("\n(2) Ein berechtigtes Interesse liegt insbesondere vor, wenn\n1. der Mieter seine Pflichten verletzt hat,\n  a) schuldhaft oder\n  b) nicht unerheblich,\n2. der Vermieter die Räume benötigt.", block)
        block = fmt.section_block(bgb, "573a")
        self.assertIn("Die Wohnfläche beträgt höchstens 50 m².", block)
        self.assertIn("Stufe | Frist\n1 | drei Monate", block)
        self.assertIn("## § Art II § 600 — Übergang", bgb)
        self.assertIn("## § 700\n\nErste Fassung.", bgb)
        self.assertIn("## § 700 (2)\n\nZweite Fassung.", bgb)
        self.assertIn("## § Anlage 1 — (zu § 1) Muster\n\nMustersatzung\nDer Verein verfolgt „gemeinnützige“ Zwecke.", bgb)

        gg = (out / "gg.md").read_text(encoding="utf-8")
        self.assertIn("**I. Die Grundrechte**", gg)
        self.assertIn("## § Präambel\n\nIm Bewußtsein seiner Verantwortung vor Gott und den Menschen,\nhat sich das Deutsche Volk", gg)
        self.assertIn("## § Art 1\n\n(1) Die Würde des Menschen ist unantastbar.", gg)

        citations = json.loads((out / "citations.json").read_text(encoding="utf-8"))
        site = "https://www.gesetze-im-internet.de"
        self.assertEqual(citations["bgb.md#573"], {"cite": "§ 573 BGB", "url": f"{site}/bgb/__573.html"})
        self.assertEqual(citations["bgb.md#573a"], {"cite": "§ 573a BGB", "url": f"{site}/bgb/__573a.html"})
        self.assertEqual(citations["bgb.md#Art II § 600"], {"cite": "Art. II § 600 BGB", "url": f"{site}/bgb/art_ii__600.html"})
        # Two norms with one number get page names the site picks itself, so they point into the full text.
        self.assertEqual(citations["bgb.md#700 (2)"]["url"], f"{site}/bgb/BJNR001950896.html#BJNR001950896BJNE070202377")
        self.assertEqual(citations["bgb.md#Anlage 1"], {"cite": "Anlage 1 BGB", "url": f"{site}/bgb/anlage_1.html"})
        self.assertEqual(citations["gg.md#Art 1"], {"cite": "Art. 1 GG", "url": f"{site}/gg/art_1.html"})
        self.assertEqual(citations["gg.md#Art 12a"], {"cite": "Art. 12a GG", "url": f"{site}/gg/art_12a.html"})
        self.assertEqual(citations["gg.md#Präambel"]["url"], f"{site}/gg/pr_ambel.html")
        self.assertEqual(fmt.check(out, [("§ 573 BGB", "berechtigtes Interesse"), ("Art. 1 GG", "Die Würde des Menschen ist unantastbar.")], 10), [])


if __name__ == "__main__":
    unittest.main()
