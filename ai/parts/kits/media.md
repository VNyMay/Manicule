### Media (pictures, links, codes, icons, flags)

Picture paths are relative to the document, like `assets/photo.jpg` (pictures the writer adds are saved in the `assets` folder). Only use files that exist. Picture blocks take the figure options `caption:`, `source:`, `id:`, `width:`, `align:` and `wrap:`; with a caption they are numbered figures, without one they are plain pictures.

**Cropped picture** `:::crop` with `src:`, `ratio: 1:1` (or `4:3`, `3:2`, `16:9`, `3:4`, `2:3`, `square`), `shape: circle`, `focus: top` (which part to keep: `top`, `bottom`, `left`, `right`, `center`, or `30% 40%`), `zoom: 1.5` (1 to 5), `border: yes` (a thin frame). **Banner** `:::banner` is a full-width strip (`ratio: 3:1` by default, also `2:1`, `4:1`). **Full-page picture** `:::fullpage` with `src:` fills a whole page edge to edge; a caption sits in a white band at the bottom.

**Side caption** `:::sidecap` with `src:`, `caption:`, `side: left` (caption on the left; right by default) and `width: 60%` (the picture's share, 25% to 80%).

**Labelled picture** `:::labelled` with `src:`, then `---` and one label per line as `across%, down% | label` measured from the top left of the picture. `style: numbers` (default) puts numbered markers on the picture and a key below; `style: labels` writes the labels beside the picture with leader lines. `scale: 50 µm = 20%` draws a scale bar that long.

```
:::labelled
src: assets/cell.jpg
style: labels
caption: A plant cell.
---
42%, 38% | Nucleus
80%, 20% | Cell wall
:::
```

**Before and after** `:::beforeafter` with `before:`, `after:`, `ratio:`, `labels: Before, After`, `style: split` (one picture, left half before and right half after; side by side by default). **Photo grid** `:::photogrid` with `cols: 3`, `ratio: 4:3`, `layout: feature` (the first picture large), then `---` and one picture per line, optionally `path | caption`. **Portrait** `:::portrait` with `src:`, `name:`, `role:`, `quote: yes`, `shape: square`, `size: small|large`, `side: right`, then `---` and the person's words or biography. **Screenshot** `:::screenshot` with `src:`, `frame: browser|window|phone|none`, `address: example.com/page` (browser) or `title:` (window).

**Link card** `:::linkcard` with `link:`, `title:`, `site:`, `about:`, `image:` (a saved picture) and `qr: no` to hide the QR code. **Video card** `:::videocard` with `link:`, `title:`, `channel:`, `length: 12:34`, `image:`. **Further reading** `:::readinglist` takes one line per link, `Title | https://address | note` (title and note optional); `qr: no`, `numbers: yes`. **Book card** `:::bookcard` with `isbn:`, `title:`, `author:`, `publisher:`, `year:`, `cover:`, `barcode: no`, then optional `---` and a note. **Quoted post** `:::socialpost` with `name:`, `handle:`, `date:`, `platform:`, `link:`, `image:`, then `---` and the words of the post. Never invent titles or details for real addresses.

**Barcodes** `:::barcode` with `type:` (`ean13`, `ean8`, `upca`, `upce`, `isbn`, `code128` default, `code39`, `itf14`, `codabar`, `datamatrix`, `pdf417`, `aztec`), `size: small|medium|large`, `text: no`, `height: 15mm`, then `---` and one code per line as `code | label`. Retail codes need valid check digits; an ISBN may carry a price add-on as `978-0-306-40615-7+51299`.

**QR codes for actions.** `:::wifi` with `network:`, `password:`, `security: WPA|WEP|none`, `hidden: yes`, `show-password: no`, `label:`. `:::vcard` (a contact) with `name:`, `job:`, `org:`, `phone:`, `mobile:`, `email:`, `web:`, `address:`, `details: no`. `:::eventqr` with `title:`, `start: 2027-03-14 19:00`, `end: 21:00` (or a full date), `place:`, `about:`. All take `size:` and `align: left|center|right`. For a plain link QR code use `:::qr`.

**Icons** `:::icons` with one line per icon, `name | label | text` (Tabler icon names such as `truck`, `leaf`, `phone`, `mail`, `map-pin`, `clock`, `shield-check`), `layout: list` (row by default), `size: small|large`, `colour: accent`. **Flags** `:::flags` with one country per line (name or two-letter code), optionally `| note`; `layout: list`, `size:`, `names: no`.

```
:::icons
truck | Free delivery | On every order
leaf | Recycled packaging
:::
```
