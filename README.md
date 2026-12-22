<p align="center"><img src="studio/icon.png" width="112" alt="Manicule logo"></p>

<h1 align="center">Manicule</h1>

<p align="center"><b>Just write. It formats itself. Free download.</b></p>

<p align="center"><a href="https://vnymay.github.io/Manicule/">Website</a> · <a href="https://github.com/VNyMay/Manicule/releases/latest">Latest release</a></p>

Manicule is a writing app for essays, reports, papers, letters and worksheets. You write on the page exactly as it will print, and the cover, contents, page numbers, citations and word count sort themselves out. No fighting the formatting.

It is for anyone who writes: school, university, teaching, work. On first launch you say what you write for and it offers the right templates, from a plain essay or research paper to a teacher's worksheet with an answer key. IB Diploma students get the full set (EE, TOK, CAS, every IA) with a checklist from the criteria.

## What's in it

- **Write** on the page exactly as it will print. Tables, charts, equations, maps, code and footnotes go in with **/**.
- **Insert** over 400 ready-made blocks: charts, diagrams, maths, science, planning, forms, puzzles and code, all drawn for print. Browse them as a gallery, a side sheet or a dropdown, and right-click any block to see it bigger.
- **Spelling** in British or American English, with suggestions when you right-click a word.
- **Cite** with **@** in APA, MLA, Harvard, Chicago or IEEE. The reference list builds itself.
- **Comment** in six colours, name what each colour means, reply, and keep it all inside the document file.
- **Files** (Ctrl+O) to browse, open, rename, move and organise your documents.
- **Check** your word count and anything left to fix, including sources missing details their style needs.
- **Questions** for worksheets, quizzes and exam papers, with marks, answer lines and an answer key. Word searches, crosswords and sudoku are built for you from your own words.
- **Open Word files** and keep their headings, lists, tables, notes and equations.
- **Think** and **Proof**: an evidence board that shows which claims still need evidence, with a dated history of the map, and a writing record that helps show the work is yours.
- **Edit the page edges** in place: headers, footers, page numbers and footnotes.
- **Mani**, the hand from the logo, points at numbers and quotes that have no source yet, and guides the first lessons. It never changes or suggests your words. It follows simple rules, not AI, and you can turn it off in App settings.
- **Learn Manicule** in Help: short hands-on lessons on a real document, with Mani as your guide.
- **Export** from one sheet with a live preview: a print-ready PDF, a Word document, or your map as PNG, SVG or PDF.

No AI, no account, and it works offline. Your writing stays on your computer. It adjusts its effects to the computer it runs on.

## Get it

**Windows:** download `Manicule-Setup.exe` from the [latest release](https://github.com/VNyMay/Manicule/releases/latest) and run it. If Windows warns you, press **More info**, then **Run anyway** (the app just isn't signed yet). It updates itself after that.

**Mac or Linux:** paste this in Terminal:

```
curl -fsSL https://raw.githubusercontent.com/VNyMay/Manicule/main/install.sh | bash
```

## Quick tips

- Type **/** or press **Insert** for tables, charts, equations and footnotes.
- Type **@** to cite a source.
- Press **Ctrl+O** to find any document.
- Press **Check** before you send it.
- Keep your documents in OneDrive or Google Drive and they're backed up for free.
- Stuck? Upload `AI Prompt.txt` to any AI chat and just ask.

<details>
<summary>Other ways to run it</summary>

- From a downloaded copy: `bash install.sh`
- Docker: `docker compose up -d`, then open http://localhost:8787
- By hand: Python 3.10+, Node.js 18+ and Chrome, then `python3 studio/serve.py`
</details>

<sub>Free code signing on Windows provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/) ([policy](CODE_SIGNING_POLICY.md)). MIT licence, see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).</sub>
