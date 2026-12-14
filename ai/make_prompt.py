"""Builds the AI skill from its parts, so nothing drifts apart.

  ai/parts/browser-intro.md       who the AI is, the rules, the interview, what to give back
  ai/parts/craft.md               design judgment: looks, pictures, pages, fonts, self-critique
  ai/parts/style-interview.md     the 5 / 10 / 20 question interview about the look + the style samples loop
  ai/parts/app-views.md           Think, Shape and Proof: what they build from the file, and the Proof honesty rules
  ai/parts/cheatsheet.md          the whole syntax on one page
  ai/parts/mistakes.md            the mistakes that happen most + the pre-flight checklist
  ai/parts/format-reference.md    every setting and block, with all options
  ai/templates/*.txt              ready-made starting files for each kind of document

  ai/parts/guide.md               the short guide: any document, step by step, pictures as named slots, the blocks used most
  ai/parts/types/*.md             what each kind of document needs, added to the guide with its kits

Outputs (run again after changing any part):
  AI Prompt.txt                        the short guide, for any browser AI chat (ChatGPT, Claude.ai, Gemini ...)
  ai/prompts/*.txt, index.json         the guide tailored to each kind of document, plus the full skill, for the app's AI hub
  ai/skill/manicule/SKILL.md          the full skill with front matter (Claude Code: copy the folder to ~/.claude/skills/)
  Manicule Skill.zip                   the same, zipped for uploading as a skill in Claude.ai

Usage:  python ai/make_prompt.py
"""
import json
import re
import sys
import zipfile
from pathlib import Path

AI = Path(__file__).resolve().parent
ROOT = AI.parent
MARKER = "<!-- CRAFT -->"
STYLE_MARKER = "<!-- STYLE -->"
FRONT = """---
name: manicule
description: Turns someone's writing, plus the paths of their images, tables and code, into one plain-text file that the Manicule program on their computer makes into a beautifully typeset PDF. Use when someone wants an essay, report, paper, letter or any other document typeset, formatted or built with Manicule.
---

"""
TEMPLATES = [
    ("extended-essay.txt", "Extended Essay or any long research essay (cover, contents, numbered sections)"),
    ("tok-exhibition.txt", "TOK exhibition: one object per page, a small picture beside each, no cover or contents"),
    ("tok-essay.txt", "TOK essay or any medium-length essay answering a set title (title block, flowing sections)"),
    ("science-ia.txt", "Science or maths IA, lab report: data tables, charts, equations"),
    ("history-essay.txt", "History, geography, economics or humanities essay: pictures, timeline, references"),
    ("cs-ia.txt", "Computer Science IA or a report with code, screenshots and diagrams"),
    ("blank.txt", "Anything else: the smallest possible starting file"),
]
FOOTER = """
## Last reminder

Start now with Step 0: ask the student to paste the result of **List my files.bat** (or to type the full path of each image, data file and code file). Do not write the essay file until the student has confirmed the table in Step 8. Your words stay the student's; the layout is yours. Copy from the cheat sheet and the templates; do not improvise syntax.
"""


KINDS = [
    ("general", "Anything", "", [], []),
    ("essay", "Essay", "essay.md", ["citations", "humanities"], ["Maps (geography, ESS, history, digital society, economics)"]),
    ("report", "Report", "report.md", ["charts", "diagrams2", "citations"], ["Tables"]),
    ("research", "Research paper", "research.md", ["citations", "charts", "layout"], ["Equations written as plain text (preferred for students)", "Cross-references", "Appendices"]),
    ("science", "Lab report", "science.md", ["sciences", "science"], ["Tables", "Equations written as plain text (preferred for students)", "Chemistry, molecules and sheet music"]),
    ("maths", "Maths", "maths.md", ["mathstats", "maths"], ["Equations written as plain text (preferred for students)", "Highlighted boxes and theorems"]),
    ("code", "Code project", "code.md", ["tech", "software", "cs"], []),
    ("letter", "Letter or CV", "letter.md", ["document", "publishing"], []),
    ("worksheet", "Worksheet or quiz", "worksheet.md", ["forms", "layout"], []),
    ("plan", "Plan or proposal", "plan.md", ["planning", "business", "charts"], []),
]
FULL = ("everything", "Full guide")
WRITER = [(r"\bStudents\b", "Writers"), (r"\bstudents\b", "writers"), (r"\bStudent\b", "Writer"), (r"\bstudent\b", "writer")]
EXTRA = """## More blocks for this kind of document

The blocks below follow the same rules as the ones above. Use them only when the material calls for them. Pictures are always slots, never paths: where a block below shows a picture path, use a picture slot in a `:::figure` instead."""


def part(name):
    return (AI / "parts" / name).read_text(encoding="utf-8").strip()


def kit_docs():
    folder = AI / "parts" / "kits"
    return [path.read_text(encoding="utf-8").strip() for path in sorted(folder.glob("*.md"))]


def reference(title):
    text = part("format-reference.md")
    start = text.index(f"\n### {title}\n")
    found = re.search(r"\n#{2,3} (?!#)", text[start + 5 :])
    end = start + 5 + found.start() if found else len(text)
    while text.count("```", start, end) % 2:
        found = re.search(r"\n#{2,3} (?!#)", text[end + 1 :])
        end = end + 1 + found.start() if found else len(text)
    return text[start:end].strip()


def general(text):
    for pattern, word in WRITER:
        text = re.sub(pattern, word, text)
    return text


def words(text):
    return len(text.split())


def tidy(body):
    return re.sub(r"\n{3,}", "\n\n", body.rstrip() + "\n")


def full():
    intro = part("browser-intro.md")
    if MARKER not in intro:
        sys.exit(f"ai/parts/browser-intro.md must contain {MARKER}")
    sections = [
        intro.replace(MARKER, part("craft.md")).replace(STYLE_MARKER, part("style-interview.md")),
        part("app-views.md"),
        part("cheatsheet.md"),
        part("mistakes.md"),
        part("format-reference.md").replace("# Format reference", "## The format reference (every setting and block)", 1),
        *kit_docs(),
    ]
    templates = ["## Templates\n\nStart from the template that matches the document type. Replace every `{{...}}` with the student's own material, delete what the student does not have, and keep the settings unless the confirmed table says otherwise."]
    for name, use in TEMPLATES:
        text = (AI / "templates" / name).read_text(encoding="utf-8").rstrip()
        templates.append(f"### Template `{name}`: {use}\n\n````\n{text}\n````")
    sections.append("\n\n".join(templates))
    return tidy("\n\n".join(sections).rstrip() + "\n" + FOOTER)


def tailored(brief, kits, refs):
    sections = [part("guide.md")]
    if brief:
        sections.append(part(f"types/{brief}"))
    added = [reference(title) for title in refs] + [part(f"kits/{kit}.md") for kit in kits]
    if added:
        sections += [EXTRA, *added]
    return tidy(general("\n\n".join(sections)))


def prompts():
    made = [(ident, name, tailored(brief, kits, refs)) for ident, name, brief, kits, refs in KINDS]
    return made + [(*FULL, full())]


def zipped(path):
    try:
        with zipfile.ZipFile(path) as z:
            return z.read("manicule/SKILL.md").decode("utf-8")
    except (OSError, KeyError, zipfile.BadZipFile):
        return None


def build():
    made = prompts()
    folder = AI / "prompts"
    folder.mkdir(exist_ok=True)
    for stale in folder.glob("*.txt"):
        stale.unlink()
    index = []
    for ident, name, body in made:
        (folder / f"{ident}.txt").write_text(body, encoding="utf-8", newline="\n")
        index.append({"id": ident, "name": name, "words": words(body)})
    (folder / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")
    (ROOT / "AI Prompt.txt").write_text(made[0][2], encoding="utf-8", newline="\n")
    body = made[-1][2]
    skill_dir = AI / "skill" / "manicule"
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill = FRONT + body
    saved = skill_dir / "SKILL.md"
    if not saved.is_file() or saved.read_text(encoding="utf-8") != skill:
        saved.write_text(skill, encoding="utf-8", newline="\n")
    if zipped(ROOT / "Manicule Skill.zip") != skill:
        with zipfile.ZipFile(ROOT / "Manicule Skill.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manicule/SKILL.md", skill)
    for item in index:
        print(f"{item['name']:<20} {item['words']:>7,} words")


if __name__ == "__main__":
    build()
