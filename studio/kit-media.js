const MEDIA_RATIOS = [['', 'Original'], ['1:1', 'Square'], ['4:3', '4:3'], ['3:2', '3:2'], ['16:9', '16:9'], ['3:4', '3:4'], ['2:3', '2:3']];
const MEDIA_FOCUS = [['', 'Centre'], ['top', 'Top'], ['bottom', 'Bottom'], ['left', 'Left'], ['right', 'Right']];
const MEDIA_SIZES = [['', 'Medium'], ['small', 'Small'], ['large', 'Large']];
const MEDIA_ALIGN = [['', 'Left'], ['center', 'Centre'], ['right', 'Right']];
const MEDIA_CODE_TYPES = [['', 'Code 128'], ['ean13', 'EAN-13'], ['ean8', 'EAN-8'], ['upca', 'UPC-A'], ['upce', 'UPC-E'], ['isbn', 'ISBN'], ['code39', 'Code 39'], ['itf14', 'ITF-14'], ['codabar', 'Codabar'], ['datamatrix', 'Data Matrix'], ['pdf417', 'PDF417'], ['aztec', 'Aztec']];
const MEDIA_PICTURE = { crop: ['src'], banner: ['src'], fullpage: ['src'], sidecap: ['src'], labelled: ['src'], screenshot: ['src'], portrait: ['src'], beforeafter: ['before', 'after'], linkcard: ['image'], videocard: ['image'], bookcard: ['cover'], socialpost: ['image'] };
const MEDIA_FILL = { linkcard: ['page', 'Fill in from the page'], videocard: ['video', 'Fill in from the video'], bookcard: ['book', 'Fill in from the ISBN'], readinglist: ['titles', 'Fill in titles'] };
const MEDIA = { root: null, seq: 0 };

registerKit({
  group: 'Media',
  words: 'picture photo image media',
  kinds: [
    {
      kind: 'crop',
      keys: { src: 'f', alt: 't' },
      label: 'Cropped image',
      iconPath: 'M6 2v14a2 2 0 0 0 2 2h14M18 22V8a2 2 0 0 0-2-2H2',
      words: 'crop trim square circle round ratio frame',
      hasBody: false,
      options: [
        { key: 'ratio', label: 'Shape', type: 'choice', choices: MEDIA_RATIOS },
        { key: 'shape', label: 'Outline', type: 'choice', choices: [['', 'Rectangle'], ['circle', 'Circle']] },
        { key: 'focus', label: 'Keep', type: 'choice', choices: MEDIA_FOCUS },
        { key: 'zoom', label: 'Zoom', type: 'number', value: 1, min: 1, max: 5 },
        { key: 'border', label: 'Thin frame', type: 'switch' },
      ],
      template: [':::crop', 'src: photo.jpg', 'ratio: 1:1', 'focus: top', 'caption: A picture cropped to a square.', ':::'],
    },
    {
      kind: 'banner',
      keys: { src: 'f', alt: 't', border: 'y' },
      label: 'Banner image',
      iconPath: 'M2 7h20v10H2zM2 14l5-3 4 3 4-2 7 4',
      words: 'banner header wide panorama strip hero',
      hasBody: false,
      options: [
        { key: 'ratio', label: 'Shape', type: 'choice', choices: [['', '3:1'], ['2:1', '2:1'], ['4:1', '4:1'], ['5:2', '5:2']] },
        { key: 'focus', label: 'Keep', type: 'choice', choices: MEDIA_FOCUS },
      ],
      template: [':::banner', 'src: photo.jpg', 'focus: center', ':::'],
    },
    {
      kind: 'fullpage',
      keys: { src: 'f', alt: 't' },
      label: 'Full-page image',
      iconPath: 'M6 2h12v20H6zM6 15l4-4 3 3 2-2 3 3',
      words: 'full page bleed edge plate poster whole',
      hasBody: false,
      layout: false,
      options: [{ key: 'focus', label: 'Keep', type: 'choice', choices: MEDIA_FOCUS }],
      template: [':::fullpage', 'src: photo.jpg', 'caption: A picture that fills the page.', ':::'],
    },
    {
      kind: 'sidecap',
      keys: { src: 'f', alt: 't', ratio: 't', focus: 't' },
      label: 'Image with side caption',
      iconPath: 'M3 5h11v14H3zM17 9h4M17 13h4M17 17h3',
      words: 'caption beside side margin note',
      hasBody: false,
      layout: false,
      options: [
        { key: 'side', label: 'Caption', type: 'choice', choices: [['', 'Right'], ['left', 'Left']] },
        { key: 'width', label: 'Image width', type: 'choice', choices: [['', '60%'], ['40%', '40%'], ['50%', '50%'], ['70%', '70%']] },
        { key: 'border', label: 'Thin frame', type: 'switch' },
      ],
      template: [':::sidecap', 'src: photo.jpg', 'caption: The caption sits beside the picture.', ':::'],
    },
    {
      kind: 'labelled',
      keys: { src: 'f', alt: 't', border: 'y' },
      label: 'Labelled image',
      iconPath: 'M3 5h13v14H3zM9 11h.01M9 11l12-4M12 15h.01M12 15l9 0',
      words: 'annotated label labels markers parts diagram numbered legend callout',
      bodyTitle: 'Labels',
      options: [
        { key: 'style', label: 'Style', type: 'choice', choices: [['', 'Numbers'], ['labels', 'Lines']] },
        { key: 'scale', label: 'Scale bar', type: 'text', placeholder: '50 \u00b5m = 20%' },
      ],
      template: [':::labelled', 'style: labels', 'caption: Parts of a bicycle.', '---', '24%, 30% | Saddle', '78%, 22% | Handlebar', '50%, 72% | Chain wheel', ':::'],
    },
    {
      kind: 'beforeafter',
      keys: { before: 'f', after: 'f', alt: 't', focus: 't' },
      label: 'Before and after',
      iconPath: 'M3 5h18v14H3zM12 3v18',
      words: 'before after compare comparison change then now',
      hasBody: false,
      options: [
        { key: 'style', label: 'Style', type: 'choice', choices: [['', 'Side by side'], ['split', 'Split']] },
        { key: 'ratio', label: 'Shape', type: 'choice', choices: MEDIA_RATIOS },
        { key: 'labels', label: 'Labels', type: 'text', placeholder: 'Before, After' },
      ],
      template: [':::beforeafter', 'before: before.jpg', 'after: after.jpg', 'caption: The same place before and after.', ':::'],
    },
    {
      kind: 'photogrid',
      keys: { gap: 't', focus: 't' },
      label: 'Image grid',
      iconPath: 'M3 3h10v10H3zM15 3h6v4h-6zM15 9h6v4h-6zM3 15h6v6H3zM11 15h10v6H11z',
      words: 'grid gallery collage mosaic contact sheet photos',
      bodyTitle: 'Images',
      options: [
        { key: 'layout', label: 'Layout', type: 'choice', choices: [['', 'Even'], ['feature', 'One large']] },
        { key: 'ratio', label: 'Shape', type: 'choice', choices: [['', '4:3'], ['1:1', 'Square'], ['3:2', '3:2'], ['16:9', '16:9'], ['3:4', '3:4']] },
        { key: 'cols', label: 'Columns', type: 'number', value: 3, min: 2, max: 5 },
      ],
      template: [':::photogrid', 'cols: 3', 'caption: Pictures from the trip.', '---', 'images/a.png', 'images/a.png', 'images/a.png', ':::'],
    },
    {
      kind: 'portrait',
      keys: { src: 'f', focus: 't' },
      label: 'Portrait',
      iconPath: 'M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c1.5-4 4.4-6 8-6s6.5 2 8 6',
      words: 'portrait person profile bio headshot quote team speaker author',
      caption: false,
      layout: false,
      bodyTitle: 'Quote or text',
      hint: 'What they said, or a short biography.',
      options: [
        { key: 'name', label: 'Name', type: 'text' },
        { key: 'role', label: 'Role', type: 'text' },
        { key: 'quote', label: 'Quotation marks', type: 'switch' },
        { key: 'shape', label: 'Image shape', type: 'choice', choices: [['', 'Round'], ['square', 'Square']] },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'side', label: 'Image side', type: 'choice', choices: [['', 'Left'], ['right', 'Right']] },
      ],
      template: [':::portrait', 'src: person.jpg', 'name: Ada Lovelace', 'role: Mathematician', 'quote: yes', '---', 'The Analytical Engine weaves algebraic patterns.', ':::'],
    },
    {
      kind: 'screenshot',
      keys: { src: 'f', alt: 't' },
      label: 'Screenshot',
      iconPath: 'M3 4h18v16H3zM3 8h18M6 6h.01',
      words: 'screenshot screen capture browser window phone app website',
      hasBody: false,
      options: [
        { key: 'frame', label: 'Frame', type: 'choice', choices: [['', 'Browser'], ['window', 'Window'], ['phone', 'Phone'], ['none', 'None']] },
        { key: 'address', label: 'Address', type: 'text', placeholder: 'example.com' },
        { key: 'title', label: 'Window title', type: 'text' },
      ],
      template: [':::screenshot', 'src: screen.png', 'address: example.com/page', 'caption: The home page.', ':::'],
    },
    {
      kind: 'linkcard',
      keys: { image: 'f' },
      label: 'Link card',
      iconPath: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
      words: 'link card website page url bookmark preview qr address',
      hasBody: false,
      caption: false,
      layout: false,
      options: [
        { key: 'link', label: 'Address', type: 'text', placeholder: 'https://' },
        { key: 'title', label: 'Title', type: 'text' },
        { key: 'site', label: 'Site', type: 'text' },
        { key: 'about', label: 'Description', type: 'text' },
        { key: 'qr', label: 'QR code', type: 'switch', value: 'yes' },
      ],
      template: [':::linkcard', 'link: https://en.wikipedia.org/wiki/Lighthouse', 'title: Lighthouse', 'site: Wikipedia', ':::'],
    },
    {
      kind: 'videocard',
      keys: { image: 'f' },
      label: 'Video card',
      iconPath: 'M3 5h18v14H3zM10 9l5 3-5 3z',
      words: 'video youtube vimeo film clip watch qr',
      hasBody: false,
      caption: false,
      layout: false,
      options: [
        { key: 'link', label: 'Address', type: 'text', placeholder: 'https://' },
        { key: 'title', label: 'Title', type: 'text' },
        { key: 'channel', label: 'Channel', type: 'text' },
        { key: 'length', label: 'Length', type: 'text', placeholder: '12:34' },
        { key: 'qr', label: 'QR code', type: 'switch', value: 'yes' },
      ],
      template: [':::videocard', 'link: https://www.youtube.com/watch?v=aqz-KE-bpKQ', 'title: Big Buck Bunny', 'channel: Blender', 'length: 10:34', ':::'],
    },
    {
      kind: 'readinglist',
      label: 'Further reading',
      iconPath: 'M4 6h.01M4 12h.01M4 18h.01M8 6h12M8 12h12M8 18h7',
      words: 'further reading links list resources websites read more qr',
      caption: false,
      layout: false,
      bodyTitle: 'Links',
      hint: 'Title | https://example.com | Note',
      options: [
        { key: 'qr', label: 'QR codes', type: 'switch', value: 'yes' },
        { key: 'numbers', label: 'Numbered', type: 'switch' },
      ],
      template: [':::readinglist', 'How lighthouses work | https://en.wikipedia.org/wiki/Lighthouse | A good place to start.', 'Fresnel lens | https://en.wikipedia.org/wiki/Fresnel_lens', ':::'],
    },
    {
      kind: 'bookcard',
      keys: { cover: 'f' },
      label: 'Book card',
      iconPath: 'M4 19V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2 2 2 0 0 0 2 2h13',
      words: 'book card cover isbn review reading novel',
      caption: false,
      layout: false,
      bodyTitle: 'Note',
      hint: 'A line or two about the book.',
      options: [
        { key: 'isbn', label: 'ISBN', type: 'text' },
        { key: 'title', label: 'Title', type: 'text' },
        { key: 'author', label: 'Author', type: 'text' },
        { key: 'publisher', label: 'Publisher', type: 'text' },
        { key: 'year', label: 'Year', type: 'text' },
        { key: 'barcode', label: 'ISBN barcode', type: 'switch', value: 'yes' },
      ],
      template: [':::bookcard', 'isbn: 978-0-14-143951-8', 'title: Pride and Prejudice', 'author: Jane Austen', 'publisher: Penguin Classics', 'year: 2003', ':::'],
    },
    {
      kind: 'socialpost',
      keys: { image: 'f' },
      label: 'Quoted post',
      iconPath: 'M4 4h16v12H8l-4 4z',
      words: 'social media post tweet quote message thread',
      caption: false,
      layout: false,
      bodyTitle: 'Post',
      hint: 'The words of the post.',
      options: [
        { key: 'name', label: 'Name', type: 'text' },
        { key: 'handle', label: 'Handle', type: 'text', placeholder: '@name' },
        { key: 'date', label: 'Date', type: 'text' },
        { key: 'platform', label: 'Where', type: 'text' },
        { key: 'link', label: 'Address', type: 'text', placeholder: 'https://' },
        { key: 'qr', label: 'QR code', type: 'switch', value: 'yes' },
      ],
      template: [':::socialpost', 'name: City Museum', 'handle: citymuseum', 'date: 3 May 2026', '---', 'Our new exhibition opens on Saturday.', ':::'],
    },
    {
      kind: 'barcode',
      keys: { height: 't' },
      label: 'Barcode',
      iconPath: 'M4 5v14M7 5v14M10 5v14M14 5v14M16 5v14M20 5v14',
      words: 'barcode ean upc isbn code128 code39 data matrix pdf417 aztec label product',
      caption: false,
      layout: false,
      bodyTitle: 'Codes',
      hint: '5901234123457 | Label',
      options: [
        { key: 'type', label: 'Type', type: 'choice', choices: MEDIA_CODE_TYPES },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'text', label: 'Numbers under it', type: 'switch', value: 'yes' },
      ],
      template: [':::barcode', 'type: ean13', '---', '5901234123457', ':::'],
    },
    {
      kind: 'wifi',
      label: 'Wi-Fi QR code',
      iconPath: 'M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M12 19.5h.01',
      words: 'wifi wi-fi wireless network password qr guest',
      hasBody: false,
      caption: false,
      layout: false,
      options: [
        { key: 'network', label: 'Network', type: 'text' },
        { key: 'password', label: 'Password', type: 'text' },
        { key: 'security', label: 'Security', type: 'choice', choices: [['', 'WPA'], ['wep', 'WEP'], ['none', 'None']] },
        { key: 'label', label: 'Heading', type: 'text' },
        { key: 'show-password', label: 'Print the password', type: 'switch', value: 'yes' },
        { key: 'hidden', label: 'Hidden network', type: 'switch' },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'align', label: 'Place', type: 'choice', choices: MEDIA_ALIGN },
      ],
      template: [':::wifi', 'network: Cafe Guest', 'password: coffee-and-cake', ':::'],
    },
    {
      kind: 'vcard',
      keys: { mobile: 't' },
      label: 'Contact QR code',
      iconPath: 'M3 5h18v14H3zM8 9a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM5 17c.8-1.6 1.8-2.4 3-2.4s2.2.8 3 2.4M14 9h4M14 13h4',
      words: 'contact vcard business card phone email address qr',
      hasBody: false,
      caption: false,
      layout: false,
      options: [
        { key: 'name', label: 'Name', type: 'text' },
        { key: 'job', label: 'Job', type: 'text' },
        { key: 'org', label: 'Organisation', type: 'text' },
        { key: 'phone', label: 'Phone', type: 'text' },
        { key: 'email', label: 'Email', type: 'text' },
        { key: 'web', label: 'Website', type: 'text' },
        { key: 'address', label: 'Address', type: 'text' },
        { key: 'details', label: 'Print the details', type: 'switch', value: 'yes' },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'align', label: 'Place', type: 'choice', choices: MEDIA_ALIGN },
      ],
      template: [':::vcard', 'name: Ada Lovelace', 'job: Analyst', 'phone: +44 20 7946 0000', 'email: ada@example.com', ':::'],
    },
    {
      kind: 'eventqr',
      label: 'Event QR code',
      iconPath: 'M4 5h16v15H4zM4 10h16M8 3v4M16 3v4',
      words: 'event calendar date invitation meeting save the date qr',
      hasBody: false,
      caption: false,
      layout: false,
      options: [
        { key: 'title', label: 'Event', type: 'text' },
        { key: 'start', label: 'Starts', type: 'text', placeholder: '2027-03-14 19:00' },
        { key: 'end', label: 'Ends', type: 'text', placeholder: '21:00' },
        { key: 'place', label: 'Place', type: 'text' },
        { key: 'about', label: 'Details', type: 'text' },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'align', label: 'Place on page', type: 'choice', choices: MEDIA_ALIGN },
      ],
      template: [':::eventqr', 'title: Spring concert', 'start: 2027-03-14 19:00', 'end: 21:00', 'place: Town Hall', ':::'],
    },
    {
      kind: 'icons',
      label: 'Icons',
      iconPath: 'M12 3l2.6 5.6 6 .7-4.5 4 1.3 6-5.4-3-5.4 3 1.3-6-4.5-4 6-.7z',
      words: 'icons icon symbols pictograms features key legend',
      caption: false,
      layout: false,
      bodyTitle: 'Icons',
      hint: 'truck | Free delivery | On every order',
      options: [
        { key: 'layout', label: 'Layout', type: 'choice', choices: [['', 'Row'], ['list', 'List']] },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'colour', label: 'Colour', type: 'choice', choices: [['', 'Ink'], ['accent', 'Colour']] },
      ],
      template: [':::icons', 'truck | Free delivery', 'shield-check | Two-year warranty', 'leaf | Recycled packaging', ':::'],
    },
    {
      kind: 'flags',
      label: 'Flags',
      iconPath: 'M5 21V4M5 4h12l-2 4 2 4H5',
      words: 'flags flag country countries nations',
      caption: false,
      layout: false,
      bodyTitle: 'Countries',
      hint: 'France | Note',
      options: [
        { key: 'layout', label: 'Layout', type: 'choice', choices: [['', 'Row'], ['list', 'List']] },
        { key: 'size', label: 'Size', type: 'choice', choices: MEDIA_SIZES },
        { key: 'names', label: 'Names', type: 'switch', value: 'yes' },
      ],
      template: [':::flags', 'France', 'Japan', 'Kenya', ':::'],
    },
  ],
});

function mediaCredit(model, found) {
  if (found.credit && typeof rowSet === 'function' && 'source' in (BLOCKS[model.name] || BLOCKS.figure).keys && !rowGet(model, 'source')) rowSet(model, 'source', found.credit);
}

function mediaPicker(model, key) {
  const pick = (path) => {
    rowSet(model, key, path);
    commitPanel(150);
    renderPanel();
  };
  const find = h('button', {
    type: 'button',
    class: 'pill ghost small km-find',
    html: `${icon('search', 15)}<span>Free images</span>`,
    onclick: () => mediaSearchOpen({
      onPick: (found) => {
        mediaCredit(model, found);
        pick(found.path);
      },
    }),
  });
  return h('div', { class: 'km-pick' }, fileChooser({ value: rowGet(model, key), accept: 'image/*', onPick: pick, label: 'Choose image' }), find);
}

function mediaPictures(model) {
  const keys = MEDIA_PICTURE[model.name] || ['src'];
  const names = { before: 'Before', after: 'After', image: 'Image', cover: 'Cover', src: 'Image' };
  return keys.map((key) => section(keys.length > 1 || key !== 'src' ? names[key] : 'Image', mediaPicker(model, key)));
}

function mediaBoard(model) {
  const url = fileUrl(rowGet(model, 'src'));
  if (!url) return null;
  const board = h('div', { class: 'km-board', title: 'Click the image to add a label there' });
  const picture = h('img', { src: url, alt: '', draggable: 'false' });
  board.append(picture);
  const items = (typeof rowItems === 'function' && rowItems('labelled', model.body)) || [];
  items.filter((item) => item.type === 'item').forEach((item, index) => {
    board.append(h('span', { class: 'km-pin', text: String(index + 1), style: `left:${Number(item.x) || 0}%;top:${Number(item.y) || 0}%` }));
  });
  board.addEventListener('click', (event) => {
    const box = picture.getBoundingClientRect();
    const x = Math.round(((event.clientX - box.left) / box.width) * 1000) / 10;
    const y = Math.round(((event.clientY - box.top) / box.height) * 1000) / 10;
    if (x < 0 || x > 100 || y < 0 || y > 100) return;
    model.body = [...model.body.filter((text) => text.trim()), `${x}%, ${y}% | `];
    commitPanel(150);
    renderPanel();
    requestAnimationFrame(() => {
      const inputs = [...document.querySelectorAll('#panel .rw-in[data-k="text"]')];
      if (inputs.length) inputs[inputs.length - 1].focus();
    });
  });
  return section('Place labels', board);
}

function mediaFill(model) {
  const [action, label] = MEDIA_FILL[model.name];
  const button = h('button', { type: 'button', class: 'pill soft small km-fill', html: `${icon('link', 15)}<span>${label}</span>` });
  button.addEventListener('click', async () => {
    if (button.classList.contains('busy')) return;
    const ask = {};
    if (action === 'book') ask.isbn = rowGet(model, 'isbn');
    else if (action === 'titles') ask.links = (rowItems('readinglist', model.body) || []).filter((item) => item.type === 'item' && !item.title.trim()).map((item) => item.link);
    else ask.url = rowGet(model, 'link');
    if (action === 'titles' && !ask.links.length) return toast('Every link already has a title');
    if (action !== 'titles' && !Object.values(ask)[0]) return toast(action === 'book' ? 'Type the ISBN first' : 'Paste the address first');
    button.classList.add('busy');
    const seq = (MEDIA.seq += 1);
    let found = null;
    try {
      found = await api(`/api/kit/media/${action}`, ask);
    } catch (error) {
      found = { error: 'The app could not be reached' };
    }
    button.classList.remove('busy');
    if (seq !== MEDIA.seq || !S.panel || S.panel.model !== model) return;
    if (!found || found.error) return toast((found && found.error) || 'Nothing was found', true);
    if (action === 'titles') {
      const items = rowItems('readinglist', model.body);
      items.forEach((item) => {
        if (item.type === 'item' && !item.title.trim() && found.titles[item.link]) item.title = found.titles[item.link];
      });
      model.body = rowLines('readinglist', items);
    } else {
      const keys = { page: ['title', 'site', 'about', 'image'], video: ['title', 'channel', 'length', 'image'], book: ['title', 'author', 'publisher', 'year', 'cover'] }[action];
      keys.forEach((key) => {
        if (found[key]) rowSet(model, key, found[key]);
      });
    }
    commitPanel(150);
    renderPanel();
  });
  return section(null, button);
}

function mediaGlyphs(model, kind) {
  const holder = h('div', { class: 'km-glyphs' });
  const input = h('input', { type: 'text', spellcheck: 'false', placeholder: kind === 'icons' ? 'Search icons' : 'Search countries' });
  const grid = h('div', { class: 'km-glyph-grid', hidden: true });
  let timer = 0;
  let seq = 0;
  const add = (line) => {
    model.body = [...model.body.filter((text) => text.trim()), line];
    MEDIA.again = kind;
    commitPanel(150);
    renderPanel();
  };
  const show = async () => {
    const mine = (seq += 1);
    let found = null;
    try {
      found = await api(`/api/kit/media/${kind}`, { query: input.value });
    } catch (error) {
      found = null;
    }
    if (mine !== seq || !found || !found.items) return;
    grid.replaceChildren(...found.items.slice(0, input.value.trim() ? 24 : 12).map((item, index) => {
      const art = kind === 'icons'
        ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${item.svg}</svg>`
        : `<img alt="" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(item.svg)}">`;
      const tile = h('button', { type: 'button', class: `km-glyph-tile km-${kind}-tile`, title: kind === 'icons' ? item.name : item.name, html: art, style: `--i:${Math.min(index, 24)}` });
      tile.addEventListener('mousedown', (event) => event.preventDefault());
      tile.addEventListener('click', () => add(kind === 'icons' ? `${item.name} | ` : item.name));
      return tile;
    }));
    if (!grid.hidden || !grid.childElementCount) return;
    grid.hidden = false;
    if (!rowsCalm()) growIn(grid);
  };
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(show, 160);
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      const first = grid.querySelector('button');
      if (first) first.click();
    }
  });
  input.addEventListener('focus', show);
  holder.append(h('div', { class: 'field' }, input), grid);
  if (MEDIA.again === kind) requestAnimationFrame(() => input.focus({ preventScroll: true }));
  MEDIA.again = '';
  return section(kind === 'icons' ? 'Add an icon' : 'Add a flag', holder);
}

function mediaPanels() {
  if (typeof document === 'undefined' || typeof PANELS === 'undefined') return;
  Object.keys(MEDIA_PICTURE).forEach((kind) => {
    const base = PANELS[kind];
    if (!base) return;
    PANELS[kind] = (model, body, range) => {
      if (MEDIA_FILL[kind]) body.append(mediaFill(model));
      if (kind !== 'linkcard' && kind !== 'videocard' && kind !== 'bookcard' && kind !== 'socialpost') body.append(...mediaPictures(model));
      if (kind === 'labelled') {
        const board = mediaBoard(model);
        if (board) body.append(board);
      }
      base(model, body, range);
      if (['linkcard', 'videocard', 'bookcard', 'socialpost'].includes(kind)) body.append(...mediaPictures(model));
    };
  });
  const list = PANELS.readinglist;
  if (list) {
    PANELS.readinglist = (model, body, range) => {
      body.append(mediaFill(model));
      list(model, body, range);
    };
  }
  ['icons', 'flags'].forEach((kind) => {
    const base = PANELS[kind];
    if (!base) return;
    PANELS[kind] = (model, body, range) => {
      base(model, body, range);
      const data = body.querySelector(':scope > .data-sec');
      if (data) data.after(mediaGlyphs(model, kind));
      else body.prepend(mediaGlyphs(model, kind));
    };
  });
  ['figure', 'image'].forEach((kind) => {
    const base = PANELS[kind];
    if (!base || base.media) return;
    PANELS[kind] = (model, body, range) => {
      base(model, body, range);
      const chooser = body.querySelector('.chooser');
      if (!chooser) return;
      const find = h('button', {
        type: 'button',
        class: 'pill ghost small km-find',
        html: `${icon('search', 15)}<span>Free images</span>`,
        onclick: () => mediaSearchOpen({
          onPick: (found) => {
            rowSet(model, 'src', found.path);
            if (found.credit && !rowGet(model, 'source')) rowSet(model, 'source', found.credit);
            commitPanel(150);
            renderPanel();
          },
        }),
      });
      const holder = h('div', { class: 'km-pick' });
      chooser.replaceWith(holder);
      holder.append(chooser, find);
    };
    PANELS[kind].media = true;
  });
}

function mediaGrow(box) {
  if (box.classList.contains('full')) return;
  const from = box.getBoundingClientRect().height / (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1);
  box.style.height = `${from}px`;
  void box.offsetHeight;
  box.classList.add('full');
  box.style.height = '';
}

function mediaSearchClose() {
  const root = MEDIA.root;
  if (!root) return;
  MEDIA.root = null;
  root.classList.add('leaving');
  setTimeout(() => root.remove(), 200);
}

function mediaSearchOpen({ onPick } = {}) {
  if (MEDIA.root) MEDIA.root.remove();
  const state = { source: localStorage.getItem('studio.media.source') || 'commons', page: 0, query: '', items: [], picked: null, seq: 0 };
  const input = h('input', { type: 'text', spellcheck: 'false', placeholder: 'Search free images', 'aria-label': 'Search free images' });
  const status = h('div', { class: 'km-status', role: 'status' });
  const grid = h('div', { class: 'km-results' });
  const more = h('button', { type: 'button', class: 'pill ghost small km-more', text: 'More' });
  more.hidden = true;
  const credit = h('div', { class: 'km-credit' });
  const insert = h('button', { type: 'button', class: 'pill cta km-insert', html: `${icon('plus', 16)}<span>Insert</span>`, disabled: true });
  const sources = segmented([{ value: 'commons', label: 'Wikimedia Commons' }, { value: 'openverse', label: 'Openverse' }], state.source, (value) => {
    state.source = value;
    localStorage.setItem('studio.media.source', value);
    if (state.query) run(state.query, 0);
  });
  const say = (text, bad = false) => {
    status.textContent = text;
    status.classList.toggle('bad', bad);
  };
  const choose = (item, tile) => {
    state.picked = item;
    grid.querySelectorAll('.km-result.on').forEach((node) => node.classList.remove('on'));
    tile.classList.add('on');
    credit.replaceChildren(h('span', { class: 'km-licence', text: item.licence || 'Free to use' }), h('span', { class: 'km-by', text: [item.title, item.creator].filter(Boolean).join(' \u00b7 ') }));
    insert.disabled = false;
  };
  const tiles = (items, from) => items.map((item, index) => {
    const tile = h('button', { type: 'button', class: 'km-result', title: [item.title, item.creator, item.licence].filter(Boolean).join('\n'), style: `--i:${Math.min(index, 20)}` });
    const image = h('img', { alt: item.title || '', loading: 'lazy', referrerpolicy: 'no-referrer', draggable: 'false' });
    image.addEventListener('load', () => tile.classList.add('ready'));
    image.addEventListener('error', () => tile.remove());
    image.src = item.thumb;
    tile.append(image, h('span', { class: 'km-tag', text: item.licence || '' }));
    tile.addEventListener('click', () => choose(item, tile));
    tile.addEventListener('dblclick', () => {
      choose(item, tile);
      take();
    });
    tile.dataset.n = String(from + index);
    return tile;
  });
  const run = async (query, page) => {
    const mine = (state.seq += 1);
    state.query = query;
    state.page = page;
    if (!page) {
      grid.replaceChildren();
      state.picked = null;
      insert.disabled = true;
      credit.replaceChildren();
    }
    more.hidden = true;
    say('Searching');
    status.classList.add('busy');
    let found = null;
    try {
      found = await api('/api/kit/media/pictures', { query, source: state.source, page });
    } catch (error) {
      found = { error: 'The app could not be reached' };
    }
    if (mine !== state.seq || !MEDIA.root) return;
    status.classList.remove('busy');
    if (found.error) return say(found.error, true);
    const items = found.items || [];
    if (!items.length && !page) return say('Nothing found. Try other words');
    say('');
    mediaGrow(box);
    grid.append(...tiles(items, grid.children.length));
    more.hidden = items.length < 20;
  };
  const take = async () => {
    if (!state.picked || insert.classList.contains('busy')) return;
    insert.classList.add('busy');
    say('Saving the image in your document folder');
    let found = null;
    try {
      found = await api('/api/kit/media/picture', { item: state.picked });
    } catch (error) {
      found = { error: 'The app could not be reached' };
    }
    insert.classList.remove('busy');
    if (MEDIA.root !== root) return;
    if (found.error) return say(found.error, true);
    mediaSearchClose();
    if (onPick) onPick(found);
  };
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && input.value.trim()) {
      event.preventDefault();
      run(input.value.trim(), 0);
    }
  });
  more.addEventListener('click', () => run(state.query, state.page + 1));
  insert.addEventListener('click', take);
  const box = h(
    'div',
    { class: 'src-box km-box', role: 'dialog', 'aria-label': 'Free images' },
    h('div', { class: 'src-head' }, h('div', { class: 'src-title', text: 'Free images' }), h('button', { type: 'button', class: 'round small src-close', title: 'Close', html: icon('close', 16), onclick: () => mediaSearchClose() })),
    h('div', { class: 'km-search' }, h('div', { class: 'field' }, input)),
    h('div', { class: 'km-sources' }, sources),
    status,
    h('div', { class: 'km-body' }, grid, more),
    h('div', { class: 'src-foot km-foot' }, credit, insert),
  );
  const root = h('div', { class: 'src-back km-back' }, box);
  root.addEventListener('mousedown', (event) => {
    if (event.target === root) mediaSearchClose();
  });
  root.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Escape') {
      event.preventDefault();
      mediaSearchClose();
    }
  });
  MEDIA.root = root;
  document.body.append(root);
  input.focus({ preventScroll: true });
}

function mediaInsertFree() {
  mediaSearchOpen({
    onPick: (found) => {
      const lines = [':::figure', `src: ${found.path}`, 'width: 70%'];
      if (found.credit) lines.push(`source: ${found.credit}`);
      flowInsertBlocks([...lines, ':::'], 'figure');
    },
  });
}

if (typeof document !== 'undefined' && typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    crop: ['An image cropped to a square, a circle or any shape.', 'Choose the image, then the shape and which part to keep.'],
    banner: ['A wide image across the page.', 'Choose an image and which part of it to keep.'],
    fullpage: ['An image that fills a whole page, edge to edge.', 'Choose a large image. It gets a page to itself.'],
    sidecap: ['An image with its caption beside it instead of below.', 'Choose the image and type the caption.'],
    labelled: ['An image with numbered markers or labels on lines.', 'Choose the image, then click it in the panel to add each label.'],
    beforeafter: ['Two images of the same thing, before and after.', 'Choose both images. They are cropped to the same shape.'],
    photogrid: ['Several images in a tidy grid with one caption.', 'Add the images in the panel and pick the layout.'],
    portrait: ['A round photo of a person beside their words or biography.', 'Choose the photo, then add the name, role and text.'],
    screenshot: ['A screenshot in a plain browser, window or phone frame.', 'Choose the screenshot and type the address shown at the top.'],
    linkcard: ['A web page as a card with its title, image, address and a QR code.', 'Paste the address and press Fill in.'],
    videocard: ['A video as a card with its thumbnail, title, channel and a QR code.', 'Paste the video address and press Fill in.'],
    readinglist: ['A list of web pages to read next, each with a QR code.', 'Paste one address per line, then press Fill in titles.'],
    bookcard: ['A book with its cover, author and ISBN barcode.', 'Type the ISBN and press Fill in.'],
    socialpost: ['A social media post quoted in print, with a link back to it.', 'Type who posted it, when, and the words.'],
    barcode: ['Product, book and label barcodes with their numbers printed.', 'Pick the type, then type one code per line.'],
    wifi: ['A QR code that joins a Wi-Fi network when scanned.', 'Type the network name and password.'],
    vcard: ['A QR code that saves a contact to a phone.', 'Type the name and the details to share.'],
    eventqr: ['A QR code that adds an event to a calendar.', 'Type the event, when it starts and where.'],
    icons: ['Clean line icons with labels, in a row or a list.', 'Search for an icon in the panel and click it to add it.'],
    flags: ['Country flags with their names.', 'Type one country per line, or search in the panel.'],
    freepicture: ['A free picture from Wikimedia Commons or Openverse, with its credit filled in.', 'Search, pick an image and press Insert. It is saved in your document folder.'],
  });
}

if (typeof document !== 'undefined' && typeof TEMPLATES !== 'undefined' && !TEMPLATES.some((item) => item.id === 'freepicture')) {
  TEMPLATES.push({ group: 'Media', id: 'freepicture', label: 'Free image', icon: 'image', kind: 'figure', words: 'free picture photo image search stock wikimedia commons openverse creative commons', action: () => mediaInsertFree() });
}

mediaPanels();

if (typeof document !== 'undefined' && !document.querySelector('link[href="kit-media.css"]')) {
  document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: 'kit-media.css' }));
}
