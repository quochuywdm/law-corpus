"""Builds a tiny sample of each state constitution's source format and checks sections, left-out notes, SIDs and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.constitutions import de, fl, ia, me, mn, nd, pa, sd, tx, va, wy  # noqa: E402


class Constitutions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.out = self.tmp / "out"

    def citations(self):
        return json.loads((self.out / "citations.json").read_text())

    def cite(self, cite):
        """The block and URL of the section with this citation."""
        for key, value in self.citations().items():
            if value["cite"] == cite:
                rel, sid = key.split("#", 1)
                return fmt.section_block((self.out / rel).read_text(), sid), value["url"]
        self.fail(f"no section cited {cite}")

    def test_texas(self):
        page = ('<html><head><title>THE TEXAS CONSTITUTION  ARTICLE 1. BILL OF RIGHTS</title></head><body><pre>'
                '<p class="center" style="font-weight:bold;">THE TEXAS CONSTITUTION</p><p class="center" style="font-weight:bold;">ARTICLE 1. BILL OF RIGHTS</p>'
                '<p class="left"><a name="1.1"></a></p><p style="text-indent:7ex;" class="left">That the general principles may be established, we declare:</p>'
                '<p style="text-indent:7ex;" class="left"><a href="https://statutes.capitol.texas.gov/Docs/CN/htm/CN.1.htm#1.3">Sec. 3.  EQUAL RIGHTS.</a>  All freemen† have equal rights.</p>'
                '<p class="left">(Feb. 15, 1876.)</p><p class="left">† The language of this provision is identical to the original.</p>'
                '<p class="left"><a name="1.4"></a></p><p style="text-indent:7ex;" class="left"><a href="x#1.4">Sec. 4.</a>  (Repealed Aug. 5, 1969.)</p>'
                '<p class="center">PROCEEDINGS</p><p class="left"><a name="1.5"></a></p>'
                '<p style="text-indent:7ex;" class="left"><a href="x#1.5">Sec. 5.  FUND II.</a>  The fund is created.</p></pre></body></html>')
        (self.src / "CN.1.htm").write_text(page)
        (self.src / "cn.pr.htm").write_text('<p class="center">PREAMBLE</p><p class="left"><a href="x">Humbly invoking the blessings of Almighty God.</a></p>')
        manifest = tx.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 4)
        block, url = self.cite("Tex. Const. art. I, § 3")
        self.assertIn("All freemen have equal rights.", block)
        self.assertNotIn("1876", block)
        self.assertNotIn("identical", block)
        self.assertEqual(url, "https://statutes.capitol.texas.gov/Docs/CN/htm/CN.1.htm#1.3")
        self.assertIn("we declare", self.cite("Tex. Const. art. I")[0])
        text = (self.out / "constitution.md").read_text()
        self.assertIn("**Proceedings**", text)
        self.assertIn("## § Art. 1, Sec. 5 — Fund II", text)
        self.assertIn("Humbly invoking", self.cite("Tex. Const. pmbl.")[0])

    def test_pennsylvania(self):
        def p(inner):
            return f'<p style="text-align:left;">{inner}</p>'
        page = ('<div class="Comment">00c101h</div>' + p("CONSTITUTION") + p("<b>Article</b>") + p("I. Declaration of Rights")
                + p("<b>Explanation of Amendment Notes.</b> Unless otherwise noted.") + p("PREAMBLE") + p("WE, the people of the Commonwealth.")
                + p("ARTICLE I") + p("DECLARATION OF RIGHTS") + p("<b>Sec.</b>") + p("1. Inherent rights of mankind.") + p("<b>Adoption.</b> Adopted 1873.")
                + p("That the general principles may be recognized, WE DECLARE THAT--")
                + '<div class="Comment">00c101s</div>' + p("<b> &#167; 1.&nbsp;&nbsp;Inherent rights of mankind.</b>") + p("All men are born equally free.")
                + '<div class="Comment">00c101v</div>' + p("(May 18, 1971, P.L.765, J.R.1)")
                + '<div class="Comment">00c110s</div>' + p("<b> &#167; 10.&nbsp;&nbsp;Initiation of criminal proceedings; twice in jeopardy;</b>") + p("eminent domain.")
                + p("No person shall be twice put in jeopardy.") + '<div class="Comment">00cax</div>' + p("Supplementary provisions."))
        (self.src / "constitution.html").write_text(page)
        manifest = pa.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 4)
        block, _ = self.cite("Pa. Const. art. I, § 1")
        self.assertIn("born equally free", block)
        self.assertNotIn("P.L.765", block)
        text = (self.out / "constitution.md").read_text()
        self.assertIn("## § Art. I, Sec. 10 — Initiation of criminal proceedings; twice in jeopardy; eminent domain", text)
        self.assertIn("WE DECLARE", self.cite("Pa. Const. art. I")[0])
        self.assertIn("WE, the people", self.cite("Pa. Const. pmbl.")[0])
        self.assertNotIn("Supplementary", text)

    def test_florida(self):
        page = ('<div class="Preamble"><p class="AlignCenter Justify">PREAMBLE</p><p>We, the people of the State of Florida.</p></div>'
                '<div class="Article"><div class="ArticleNumber"><a name="A1">ARTICLE I</a></div><div class="ArticleName">DECLARATION OF RIGHTS</div>'
                '<div class="CatchlineIndex"><div class="IndexItem"><a href="#A1S02">SECTION 2.</a></div></div>'
                '<div class="Section"><span class="Reference">1</span><span class="SectionNumber"><a name="A1S02">SECTION 2.</a></span>'
                '<span class="Catchline"><span class="CatchlineText">Basic rights.</span></span><span class="SectionBody">'
                '<div class="Subsection"><span class="Id">(a)&#x2003;</span><span class="Text">All natural persons are equal before the law.</span></div></span>'
                '<div class="History"><span class="Text HistoryText">Am. S.J.R. 917, 1974; adopted 1974.</span></div>'
                '<div class="Note"><span class="NoteTitle">Note.</span><div>This section was redesignated.</div></div></div>'
                '<div class="Section"><span class="SectionNumber"><a name="A1S03">SECTION 3.</a></span><span class="Catchline"><span class="CatchlineText">[Repealed]</span></span>'
                '<div class="History">Repealed 2000.</div></div></div><footer>Copyright</footer>')
        (self.src / "constitution.html").write_text(page)
        manifest = fl.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 2)
        block, url = self.cite("Fla. Const. art. I, § 2")
        self.assertIn("(a) All natural persons are equal", block)
        self.assertNotIn("adopted 1974", block)
        self.assertNotIn("redesignated", block)
        self.assertEqual(url, "https://www.flsenate.gov/Laws/Constitution#A1S02")

    def test_minnesota(self):
        page = ('<h2>Preamble</h2><p class="in">We, the people of the state of Minnesota.</p>'
                '<div class="article" id="article_1"><h2>ARTICLE I</h2><h2 class="header">BILL OF RIGHTS</h2>'
                '<div class="section" id="section_1_3"><h3 class="section_no">Sec. 3. <span class="headnote">Liberty of the press.</span></h3>'
                '<p class="first">The liberty of the press shall forever remain inviolate.</p><div class="note"> <p class="first">[Amended, November 8, 1988]</p></div></div>'
                'Sec. 4. <p class="first">[Repealed, November 5, 1974]</p></div><footer>footer</footer>')
        (self.src / "constitution.html").write_text(page)
        manifest = mn.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 2)
        block, url = self.cite("Minn. Const. art. I, § 3")
        self.assertIn("forever remain inviolate", block)
        self.assertNotIn("Amended", block)
        self.assertNotIn("Repealed", block)
        self.assertEqual(url, "https://www.revisor.mn.gov/constitution/#section_1_3")

    def test_virginia(self):
        page = ("<span id='va_constitution'><h2 class='heading-name'>Article I. <span class='heading-text'>Bill of Rights</span></h2>"
                "<p>A DECLARATION OF RIGHTS made by the good people of Virginia.</p>"
                "<h5>Section 8-A. Rights of victims of crime.</h5><ul class=\"section-outline\"><li>That in criminal prosecutions, the victim shall be accorded fairness.</li></ul>"
                "<h5>Section 12. Freedom of speech.</h5><p class=\"section-text\">Any citizen may freely speak, write, and publish his sentiments.</p>"
                "<p class=\"amendment\">The amendment ratified November 6, 2012, changed the heading.</p>"
                "<h2 class='heading-name'>Schedule <span class='heading-text'></span></h2><h5>Section 1. Effective date.</h5>"
                "<p class=\"section-text\">This revised Constitution shall go into effect in 1971.</p></span><nav class=\"footer-links\">x</nav>")
        (self.src / "constitution.html").write_text(page)
        manifest = va.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 4)
        block, url = self.cite("Va. Const. art. I, § 12")
        self.assertIn("freely speak", block)
        self.assertNotIn("ratified", block)
        self.assertEqual(url, "https://law.lis.virginia.gov/constitution/article1/section12/")
        self.assertIn("accorded fairness", self.cite("Va. Const. art. I, § 8-A")[0])
        self.assertEqual(self.cite("Va. Const. sched. § 1")[1], "https://law.lis.virginia.gov/constitution/article13/section1/")

    def test_wyoming(self):
        raw = ("                TITLE 97 - WYOMING CONSTITUTION\n\n               ARTICLE 1 - DECLARATION OF RIGHTS\n\n"
               "     Article 1, Section 8   Courts open to all; suits against\nstate.\n\nAll courts shall be open and every person\n\f"
               "shall have justice administered.\n\n    Article 1, Section 9   Repealed.\n\n[Repealed.]\n\n"
               "Done in open convention, at the City of Cheyenne.\n\nJohn K. Jeffrey,\n")
        (self.src / "title97.txt").write_text(raw)
        manifest = wy.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        text = (self.out / "constitution.md").read_text()
        self.assertIn("## § Art. 1, Sec. 8 — Courts open to all; suits against state", text)
        self.assertIn("every person shall have justice administered.", self.cite("Wyo. Const. art. 1, § 8")[0])
        self.assertNotIn("Jeffrey", text)

    def test_iowa(self):
        def line(x, height, *words):
            boxes, left = "", x
            for word in words:
                # A word joined to the one before ("+RTICLE") touches it, as small capitals do in the PDF.
                glued = word.startswith("+")
                word = word.lstrip("+")
                start = left if glued else left + 2.5
                boxes += f'<word xMin="{start}" yMin="100" xMax="{start + 5 * len(word)}" yMax="{100 + height}">{word}</word>'
                left = start + 5 * len(word)
            return f'<line xMin="{x}" yMin="100" xMax="400" yMax="{100 + height}">{boxes}</line>'
        bbox = "".join([
            line(64, 9.1, "TOC", "line"),
            line(77, 9.0, "Preamble.", "WE", "THE", "PEOPLE", "of", "Iowa."),
            line(239, 9.0, "A", "+RTICLE", "I."), line(227, 9.0, "BILL", "OF", "RIGHTS."),
            line(72.6, 9.0, "Sec.", "7.", "Liberty", "of", "speech.", "Every", "person", "may", "speak,"),
            line(63.6, 9.0, "write,", "and", "publish*", "his", "sentiments."),
            line(72.6, 6.0, "*In", "the", "original", "text,", "the", "word", "is", "different"),
            line(187, 8.0, "CONSTITUTION", "OF", "THE", "STATE", "OF", "IOWA", "(CODIFIED)"),
            line(72.6, 9.0, "Sec.", "8.", "Gone.", "[*", "*", "*]*"),
        ])
        (self.src / "constitution.bbox.html").write_text(bbox)
        manifest = ia.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 2)
        block, _ = self.cite("Iowa Const. art. I, § 7")
        self.assertIn("Every person may speak, write, and publish his sentiments.", block)
        self.assertNotIn("original text", block)
        self.assertIn("## § Art. I, Sec. 7 — Liberty of speech", (self.out / "constitution.md").read_text())
        self.assertIn("**Article I. Bill of Rights**", (self.out / "constitution.md").read_text())

    def test_south_dakota(self):
        article = ('<html><head><title>0N-6 BILL OF RIGHTS </title></head><body><div>ARTICLE VI</div><div>BILL OF RIGHTS</div></body></html><hr><br>'
                   '<html><head><title>0N-6-5 Freedom of speech--Truth as defense. </title></head><body>&#167;&nbsp;5.\nFreedom of speech--Truth as defense.\n'
                   'Every person may freely speak, write and publish on all subjects.<br><p><b> History:</b> Amendment proposed by SL 1945.</p></body></html><hr><br>'
                   '<html><head><meta property="og:title" content="SD 0N-6-6 - Jury trial"><style>p.s1 { color: red; }</style></head><body><div>'
                   '<p class="s1"><span>&#167; 6. </span><span>Jury trial--Reduced jury. </span><span>The right of trial by jury shall remain inviolate.</span></p>'
                   '<p><span>History:</span><span> Amendment approved 1972.</span></p></div></body></html><hr><br>'
                   '<html><head><title>0N-6-7 Repealed. </title></head><body>&#167;&nbsp;7. Repealed. Repealed by SL 1895, ch 36</body></html>')
        (self.src / "6.json").write_text(json.dumps({"CatchLine": "BILL OF RIGHTS ", "Html": article}))
        (self.src / "2.json").write_text(json.dumps({"CatchLine": "DIVISION OF THE POWERS OF GOVERNMENT ", "Html": "<div>ARTICLE II</div><div>DIVISION OF THE POWERS OF GOVERNMENT</div><p>The powers of the government are divided.</p>"}))
        manifest = sd.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 3)
        block, url = self.cite("S.D. Const. art. VI, § 5")
        self.assertIn("freely speak", block)
        self.assertNotIn("History", block)
        self.assertEqual(url, "https://sdlegislature.gov/Constitution/6-5")
        text = (self.out / "constitution.md").read_text()
        self.assertIn("## § Art. VI, Sec. 6 — Jury trial--Reduced jury", text)
        self.assertNotIn("color: red", text)
        self.assertIn("divided", self.cite("S.D. Const. art. II")[0])

    def test_delaware(self):
        page = ('<h2>ARTICLE I. BILL OF RIGHTS <span class="pull-right">nav</span></h2>'
                '<p class="noStyle section-label"><a id="P29_1882"></a>&#167; 5. Freedom of press and speech.</p>'
                '<p>Any citizen may freely speak, write and print on any subject.</p>'
                '<a href="https://legis.delaware.gov/SessionLaws?volume=84&chapter=281">84 Del. Laws, c. 281</a>'
                '<p class="noStyle section-label"><a id="P30_1900"></a>&#167; 6. [Repealed.]</p><p>[Repealed.]</p><footer><p>Contact</p></footer>')
        (self.src / "constitution-02.html").write_text(page)
        manifest = de.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        block, url = self.cite("Del. Const. art. I, § 5")
        self.assertIn("freely speak", block)
        self.assertNotIn("Del. Laws", block)
        self.assertEqual(url, "https://delcode.delaware.gov/constitution/constitution-02.html#P29_1882")

    def test_north_dakota(self):
        (self.src / "a01.txt").write_text("                ARTICLE I\n          DECLARATION OF RIGHTS\n\n"
                                          "    Section 4. Every man may freely write, speak and publish his opinions\non all subjects.\n"
                                          "    A second paragraph.\n\n         Page No. 1\n\f    Section 5. Repealed.\n")
        (self.src / "a14.txt").write_text("        ARTICLE XIV\n      ETHICS COMMISSION\n\nSection 1.\n1. The people need information to choose\n     candidates for office.\n"
                                          "2. The legislative assembly shall implement\n     this section.\n")
        (self.src / "transition_schedule.txt").write_text("     TRANSITION SCHEDULE\n    Sections 1 to 25. Repealed.\n\n    Section 26. The legislative assembly shall provide\nfor the editing of this constitution.\n")
        manifest = nd.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 3)
        block, url = self.cite("N.D. Const. art. I, § 4")
        self.assertIn("publish his opinions on all subjects.\nA second paragraph.", block)
        self.assertNotIn("Page No.", block)
        self.assertEqual(url, "https://ndlegis.gov/constit/a01.pdf")
        self.assertIn("1. The people need information to choose candidates for office.\n2. The legislative", self.cite("N.D. Const. art. XIV, § 1")[0])
        self.assertIn("editing of this constitution", self.cite("N.D. Const. trans. sched. § 26")[0])

    def test_maine(self):
        page = ('<h3><strong>PREAMBLE.</strong></h3><p><strong>Objects of government</strong>.&nbsp; We the people of Maine.</p>'
                '<a name="a1"><h3><strong>Article  I.</strong></h3></a><h4>Declaration of Rights.</h4>'
                '<p><strong>Section 4.&nbsp; Freedom of speech and publication.</strong>&nbsp; Every citizen may freely speak, write and publish sentiments on any subject.</p>'
                '<p style="margin-left:0.5in">To have a speedy trial.</p>'
                '<h3><strong>Article IV.</strong></h3><h4>Part First.</h4><h4>House of Representatives.</h4>'
                '<p><strong>Section 1.&nbsp; Legislative power.</strong>&nbsp; The legislative power shall be vested.</p>'
                '<h3><strong>Article IV.</strong></h3><h4>Part Second.</h4><h4>Senate.</h4>'
                '<p><strong>Section 1.&nbsp; Senate.</strong>&nbsp; The Senate shall consist of members.</p>'
                '<p>Note: Section 6 has been repealed.</p><p><strong>Section 7.&nbsp; Not printed.</strong></p><p>SECTION HISTORY CR 2023, c. 1 (RP).</p>'
                '<div class="const-footer"><p>Download PDF file</p></div>')
        (self.src / "constitution.html").write_text(page)
        manifest = me.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 4)
        block, url = self.cite("Me. Const. art. I, § 4")
        self.assertIn("freely speak", block)
        self.assertIn("To have a speedy trial.", block)
        self.assertEqual(url, "https://legislature.maine.gov/ros/LawsOfMaine/#Const")
        self.assertIn("The Senate shall consist", self.cite("Me. Const. art. IV, pt. 2, § 1")[0])
        text = (self.out / "constitution.md").read_text()
        self.assertIn("**Article IV, Part 1. House of Representatives**", text)
        self.assertNotIn("Note:", text)
        self.assertNotIn("SECTION HISTORY", text)


if __name__ == "__main__":
    unittest.main()
