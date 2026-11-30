# law-corpus

The statute law of several jurisdictions in one plain format, rebuilt from official open sources by GitHub Actions.
Each law set is built by GitHub Actions (`.github/workflows/build.yml`, list in `tools/sets.txt`) and published as one file, `<code>.tar.gz`, on the [`data` release](../../releases/tag/data), replaced at every build so the repository does not grow. Build logs go to the `logs` release as `<code>.log.txt`.

**This is not an official or verified legal text.** It is an automated copy of official sources. Always check the official source before relying on it.

## Jurisdictions and sources

| Branch | Law | Source | Licence of the data |
|---|---|---|---|
| `data/uk` | UK Public General Acts, Acts of the Scottish Parliament, Welsh Acts and Measures, Acts of the Northern Ireland Assembly | [legislation.gov.uk](https://www.legislation.gov.uk), via [legalize-dev/legalize-uk](https://github.com/legalize-dev/legalize-uk) | [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| `data/ca-federal` | Consolidated federal Acts of Canada (English) | [Justice Laws Website](https://laws-lois.justice.gc.ca), via [justicecanada/laws-lois-xml](https://github.com/justicecanada/laws-lois-xml) | [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada) |
| `de-federal` | German federal laws and ordinances (Gesetze und Verordnungen) | [Gesetze im Internet](https://www.gesetze-im-internet.de), published by the Federal Ministry of Justice with juris (consolidated texts, not official) | Official works without copyright (§ 5 Abs. 1 UrhG) |
| `vn-vbpl` | Vietnam's constitution, codes, laws, ordinances and normative National Assembly resolutions in force, consolidated texts (VBHN) where the page has them | [vbpl.vn](https://vbpl.vn) (Cơ sở dữ liệu quốc gia về văn bản pháp luật, Bộ Tư pháp), from its sitemap; `/api/` and `/Pages/` are never called, as its robots.txt asks. The site refuses GitHub's US machines (HTTP 403), so this set is built from Vietnam (`fetch.py vn-vbpl` then `build.py vn-vbpl` on the AI Judge Mac mini) and is not in the Actions schedule | Outside copyright (Luật Sở hữu trí tuệ, Điều 15) |
| `vn-phapdien` | Vietnam's Bộ pháp điển: current legal norms from laws, decrees and circulars, codified by topic | [phapdien.moj.gov.vn](https://phapdien.moj.gov.vn) (Bộ Tư pháp). Its robots.txt shuts out crawlers, so a person downloads the zip with the site's "Tải Bộ pháp điển" button and commits it under `sources/vn-phapdien/` | Legal normative documents are outside copyright (Luật Sở hữu trí tuệ, Điều 15) |
| `data/us-<state>` | A US state's codified statutes | The state legislature's official site (named in each branch's `manifest.json`) | Statute text is not protected by copyright (Georgia v. Public.Resource.Org, 590 U.S. 255 (2020)) |
| `us-ga`, `us-tn`, `us-ar`, `us-ms`, `us-nm`, `us-ny`, `us-in`, `us-wv` | The 2023 edition of these states' codes, for states whose official source is a LexisNexis site, sits behind a bot check, needs a key or does not answer GitHub | [reglab/statecodes](https://huggingface.co/datasets/reglab/statecodes) (Stanford RegLab), a copy of the codes on law.justia.com; not official and never updated, so laws passed since 2023 are missing | MIT (the dataset); statute text is not protected by copyright |

Attribution, as the licences require:
- UK: Contains public sector information licensed under the Open Government Licence v3.0.
- Canada: Contains information licensed under the Open Government Licence – Canada.
- Maine: the State of Maine claims copyright in its codified statutes and allows republishing with its disclaimer: "All copyrights and other rights to statutory text are reserved by the State of Maine." It is in `data/us-me`'s `manifest.json`.

Only statutes are included, not regulations or statutory instruments, except for Germany (de-federal), where federal ordinances (Verordnungen) are included too, and the US Code of Federal Regulations (us-cfr). Editorial notes and amendment footnotes are left out so the text is the law itself.

States left out or read from RegLab's copy, and why, are listed in `lawcorpus/states/registry.py`.

Ohio, Oklahoma and Washington are read although their sites' robots.txt asks crawlers to stay out, Arizona without the 120 seconds between requests its robots.txt asks for, and Massachusetts from its public API although its site terms allow only fair use (since 29/11/2026). Pages are still fetched one or two at a time with a pause between them, and no bot check is ever bypassed.

## Format of a data branch

- `manifest.json`: jurisdiction code, title, build time, source, attribution and counts.
- Law files: Markdown, one per Act or code chapter, split into `-p01`, `-p02`… when longer than about 1,500 lines. Each file has YAML frontmatter, a `# Title` line, group headings as bold lines, and one block per section starting with `## § <section id>` (optionally followed by ` — <heading>`). A block runs to the next `## § ` line or the end of the file.
- `citations.json`: `"<file>#<section id>"` → `{"cite": "...", "url": "<official page of that section>"}`.
- `INDEX/contents.md`: one line per Act or code; `INDEX/sections/<file stem>.md`: one line per section.

## Building

```
python3 build.py uk <legalize-uk checkout> out
python3 build.py ca-federal <laws-lois-xml checkout> out
python3 -m unittest discover -s tests
```

`build.py` fails when a build looks broken (too few sections, or a known section missing or wrong), so a broken source never replaces a published branch.

## Licence of the code

MIT, see `LICENSE`.
