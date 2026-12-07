# For an AI that can read files and run commands (Claude Code and similar)

Read **`AI Prompt.txt`** in the folder above this one: it is the complete skill (rules, interview, design craft, the Think, Shape and Proof views, cheat sheet, common mistakes, format reference, templates). It is written for an AI that cannot see files; you can do more, so:

- Instead of asking the student to run **List my files.bat**, list their folder yourself and read the image sizes and table headers directly.
- Essays live in the student's Manicule essays folder (Documents\Manicule unless they moved it) as `.txt` files. When you edit one, keep every `%% comment:` and `%% comment-colours:` line exactly as it is and where it is (they are the student's comments), keep `comments: on`, and never write new comment lines.
- Write the essay file next to the student's material, then check it:
  `python "<Manicule folder>\engine\build.py" "<essay>.txt" --check`
  Fix every ERROR (it prints line numbers and suggestions). Read every warning and fix or explain it.
- Build it: `python "<Manicule folder>\engine\build.py" "<essay>.txt"` and **look at the PDF** (render a few pages to images): contents, a figure page, a table page, the references. Compare it with the student's original if they gave one.
- With automatic citations, give every cited source the details its style prints (author, title, year or date, publisher, journal and volume or pages, link, access date). Manicule's Check warns about each one that is missing; ask the student for it rather than leave it out or guess.
- Browse fonts: `python "<Manicule folder>\engine\build.py" --fonts serif` (or a word). A font named in the settings is downloaded automatically.
- The student can also open the file in Manicule (Files, Ctrl+O) to see it on real pages and run Check.
- To see what Shape will make, build the slides: `python "<Manicule folder>\engine\slides.py" "<essay>.txt" --theme paper --density balanced` (themes `midnight`, `paper`, `sand`, `forest`; densities `less`, `balanced`, `more`). It writes `<essay> - Slides.pdf` and `<essay>.slides-notes.txt`; look at them, then delete them unless the student wants them.
- Never write to `<essay>.board.json` (the student's Think board) or `<essay>.record.jsonl` (the Proof record, a hash chain that shows as broken if touched). Reading them is fine. Keep the essay's file name and folder when you edit it, so both stay attached.
- The interview, the confirmation table and the rules about the student's words are **not** optional just because you can run things.
