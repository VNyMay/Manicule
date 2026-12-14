registerKit({
  group: 'Documents',
  kinds: [
    {
      kind: 'quiz',
      layout: false,
      caption: false,
      hasBody: false,
      label: 'Questions',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9.4 9.6a2.6 2.6 0 1 1 3.9 2.2c-.8.5-1.3 1-1.3 1.9M12 16.6h.01',
      keys: { show: ['', 'answers', 'blank'], style: ['', 'worksheet', 'exam'], title: 't', subtitle: 't', time: 't', fields: 't', letters: ['', 'A', 'a', '1', 'none'], columns: 'n', marks: 'y', start: 'n', colour: 't', color: 't', answer: 't' },
      template: [':::quiz', '? Which planet is closest to the Sun? [1]', '( ) Venus', '(x) Mercury', '( ) Mars', '( ) Earth', '', '? Explain why Mercury has no moons. [2]', 'lines: 2', ':::'],
      starter: [':::quiz', '?', '( )', '( )', '( )', '( )', ':::'],
    },
  ],
});

if (typeof PANELS !== 'undefined' && typeof quizPanel === 'function') PANELS.quiz = quizPanel;
if (typeof ICONS !== 'undefined') Object.assign(ICONS, { qzIn: 'M4 6h16M11 12h9M11 18h9M4 10l3.5 3L4 16', qzOut: 'M4 6h16M11 12h9M11 18h9M7.5 10 4 13l3.5 3' });
