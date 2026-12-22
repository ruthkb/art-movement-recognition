// All interface text, in Portuguese and English. Keys are shared; rooms add theirs under their id.

const PT = {
  title: 'Atlas cromático',
  tagline: 'O que a cor média de um quadro não conta',
  rooms: { cloud: 'Nuvem', galaxy: 'Galáxia', harmony: 'Harmonias', elements: 'Elementos', origin: 'Origem' },
  questions: {
    cloud: 'O que um movimento usa mais que outro?',
    galaxy: 'Que obras ficam perto, e por qual critério?',
    harmony: 'Que cores aparecem juntas mais do que o acaso explicaria?',
    elements: 'O céu ficou mais saturado? A vegetação, menos natural?',
    origin: 'De onde isto veio?',
  },
  soon: 'Em construção',
  soonText: {
    harmony: 'Uma rede de cores: cada ligação compara o que se observa com o que o acaso daria, e mostra as obras.',
    elements: 'A cor do céu, da vegetação e da pele ao longo do tempo, medida em cada parte da obra.',
    origin: 'Os gráficos de 2015, o trabalho da graduação de onde este atlas saiu.',
  },
  measured: 'O que se mede é a reprodução digital da obra: verniz, desbotamento e fotografia entram na conta.',
  skip: 'Ir para o conteúdo',
  roomsNav: 'Salas',
  language: 'Idioma',
  ground: 'Fundo', groundDark: 'escuro', groundMid: 'médio', groundLight: 'claro',
  loading: 'Carregando os dados',
  failed: 'Os dados não carregaram. Recarregue a página para tentar de novo.',
  noWebgl: 'Este navegador não abriu o WebGL 2, então a figura não aparece. O texto ao lado traz os mesmos números.',
  resetView: 'Vista inicial', zoomIn: 'Aproximar', zoomOut: 'Afastar',
  close: 'Fechar',
  hues: {
    black: 'preto', white: 'branco', grey: 'cinza', greyRed: 'cinza avermelhado', greyYellow: 'cinza amarelado', greyGreen: 'cinza esverdeado', greyBlue: 'cinza azulado',
    beige: 'bege', brown: 'marrom', pink: 'rosa', red: 'vermelho',
    orange: 'laranja', yellow: 'amarelo', olive: 'verde-amarelo', green: 'verde', teal: 'verde-azulado', blue: 'azul', violet: 'violeta',
  },
  tones: { dark: '{hue} escuro', light: '{hue} claro' },
  cloud: {
    ask: ['O que ', ' usa mais que ', '?'],
    pickA: 'Primeiro movimento', pickB: 'Segundo movimento',
    lead: 'Para {a} ter as cores de {b}, {tv} dos pixels teriam de mudar de cor. Entre duas metades dos próprios artistas de cada movimento, em média, seriam {own}.',
    leadSame: 'Escolha dois movimentos diferentes para ver o que os separa.',
    show: 'Mostrar', difference: 'Diferença', whole: 'Nuvem inteira',
    side: 'Lado', more: 'Mais em {m}',
    sample: '{works} obras, {artists} artistas', sampleOne: '{works} obras, 1 artista',
    figure: 'Nuvem de cores em 3D, no espaço OKLab. Setas giram, mais e menos aproximam, zero volta ao início. A lista de cores traz os mesmos números.',
    size: 'A área de cada ponto é a diferença: quanto da pintura de um movimento tem aquela cor a mais que a do outro.',
    sizeWhole: 'A área de cada ponto é a parte dos pixels do movimento que tem aquela cor.',
    wholeHead: 'Mais usadas em {m}',
    light: 'claro', dark: 'escuro',
    few: 'Poucos artistas: a diferença pode ser de pessoas, não do movimento.',
    spread: 'Na altura, a luminosidade. Na largura, matiz e croma, desenhados 1,6 vez mais largos: as pinturas ficam perto do cinza.',
    changed: '{a} e {b}: {tv} dos pixels diferem.',
    weights: 'Cada obra pesa o mesmo dentro do artista, e cada artista o mesmo dentro do movimento.',
  },
  galaxy: {
    ask: 'Quem fica perto de quem?',
    lead: 'As mesmas {n} obras, arrumadas por dois critérios. Das 20 vizinhas mais próximas de uma obra pela cor, em média só {common} continuam entre as 20 pelo SigLIP\u00a02, um modelo que reconhece o que a imagem mostra.',
    by: 'Perto quer dizer', color: 'Mesmas cores', siglip: 'Mesmo assunto e estilo', colorShort: 'Cor', siglipShort: 'SigLIP\u00a02',
    morph: 'Posição entre os dois critérios',
    movement: 'Destacar', all: 'Todos os movimentos',
    random: 'Sortear uma obra',
    figure: 'Mapa das obras. Setas movem, mais e menos aproximam, Enter escolhe a obra do centro, Esc desfaz, zero volta ao início.',
    note: 'O desenho (UMAP) aproxima as distâncias; as vizinhas são medidas nos dados originais.',
    pointOnly: 'Só ponto e link: a imagem não pode ser mostrada.',
    source: 'Ver a obra na fonte',
    nearColor: 'Vizinhas pela cor', nearSiglip: 'Vizinhas pelo SigLIP\u00a02',
    common: '{k} das 20 aparecem nas duas listas.', commonOne: '1 das 20 aparece nas duas listas.', commonNone: 'Nenhuma das 20 aparece nas duas listas.',
    untitled: 'Sem título', unknownYear: 'sem data',
    picked: 'Obra escolhida: {title}, {artist}.',
    now: 'Obras arrumadas por: {by}.',
    synthetic: 'Teste com {n} pontos inventados.',
  },
};

const EN = {
  title: 'Atlas cromático',
  tagline: 'What a painting’s mean colour does not tell',
  rooms: { cloud: 'Cloud', galaxy: 'Galaxy', harmony: 'Harmonies', elements: 'Elements', origin: 'Origin' },
  questions: {
    cloud: 'What does one movement use more than another?',
    galaxy: 'Which works stand close, and by which criterion?',
    harmony: 'Which colours appear together more than chance would explain?',
    elements: 'Did the sky become more saturated? Vegetation less natural?',
    origin: 'Where did this come from?',
  },
  soon: 'Being built',
  soonText: {
    harmony: 'A network of colours: each link compares what is observed with what chance would give, and shows the works.',
    elements: 'The colour of sky, vegetation and skin over time, measured in each part of the work.',
    origin: 'The 2015 charts, from the undergraduate project this atlas grew out of.',
  },
  measured: 'What is measured is the digital reproduction of the work: varnish, fading and photography all count.',
  skip: 'Skip to content',
  roomsNav: 'Rooms',
  language: 'Language',
  ground: 'Ground', groundDark: 'dark', groundMid: 'mid', groundLight: 'light',
  loading: 'Loading the data',
  failed: 'The data did not load. Reload the page to try again.',
  noWebgl: 'This browser did not open WebGL 2, so the figure is missing. The text beside it has the same numbers.',
  resetView: 'First view', zoomIn: 'Zoom in', zoomOut: 'Zoom out',
  close: 'Close',
  hues: {
    black: 'black', white: 'white', grey: 'grey', greyRed: 'reddish grey', greyYellow: 'yellowish grey', greyGreen: 'greenish grey', greyBlue: 'bluish grey',
    beige: 'beige', brown: 'brown', pink: 'pink', red: 'red', orange: 'orange',
    yellow: 'yellow', olive: 'yellow-green', green: 'green', teal: 'teal', blue: 'blue', violet: 'violet',
  },
  tones: { dark: 'dark {hue}', light: 'light {hue}' },
  cloud: {
    ask: ['What does ', ' use more than ', '?'],
    pickA: 'First movement', pickB: 'Second movement',
    lead: 'For {a} to have the colours of {b}, {tv} of its pixels would have to change colour. Between two halves of each movement’s own artists it would be {own} on average.',
    leadSame: 'Choose two different movements to see what sets them apart.',
    show: 'Show', difference: 'Difference', whole: 'Whole cloud',
    side: 'Side', more: 'More in {m}',
    sample: '{works} works, {artists} artists', sampleOne: '{works} works, 1 artist',
    figure: 'Colour cloud in 3D, in OKLab space. Arrows turn it, plus and minus zoom, zero goes back. The list of colours has the same numbers.',
    size: 'The area of each dot is the difference: how much more of one movement’s painting has that colour than the other’s.',
    sizeWhole: 'The area of each dot is the share of the movement’s pixels with that colour.',
    wholeHead: 'Most used in {m}',
    light: 'light', dark: 'dark',
    few: 'Few artists: the difference may be between people, not movements.',
    spread: 'Height is lightness. Width is hue and chroma, drawn 1.6 times wider: paintings sit close to grey.',
    changed: '{a} and {b}: {tv} of the pixels differ.',
    weights: 'Every work weighs the same within its artist, and every artist the same within the movement.',
  },
  galaxy: {
    ask: 'Who stands close to whom?',
    lead: 'The same {n} works, arranged by two criteria. Of a work’s 20 nearest neighbours by colour, only {common} on average are still among the 20 by SigLIP\u00a02, a model that recognises what a picture shows.',
    by: 'Close means', color: 'Same colours', siglip: 'Same subject and style', colorShort: 'Colour', siglipShort: 'SigLIP\u00a02',
    morph: 'Position between the two criteria',
    movement: 'Bring forward', all: 'All movements',
    random: 'Pick a work at random',
    figure: 'Map of the works. Arrows move, plus and minus zoom, Enter picks the work in the centre, Escape clears, zero goes back.',
    note: 'The drawing (UMAP) approximates distances; neighbours are measured in the original data.',
    pointOnly: 'Point and link only: the image may not be shown.',
    source: 'See the work at its source',
    nearColor: 'Neighbours by colour', nearSiglip: 'Neighbours by SigLIP\u00a02',
    common: '{k} of the 20 are in both lists.', commonOne: '1 of the 20 is in both lists.', commonNone: 'None of the 20 is in both lists.',
    untitled: 'Untitled', unknownYear: 'no date',
    picked: 'Work chosen: {title}, {artist}.',
    now: 'Works arranged by: {by}.',
    synthetic: 'Test with {n} made-up points.',
  },
};

const STRINGS = { pt: PT, en: EN };

export function pickLanguage() {
  const asked = new URLSearchParams(location.search).get('lang');
  if (asked in STRINGS) return asked;
  return navigator.language?.toLowerCase().startsWith('pt') ? 'pt' : 'en';
}

export function createText(lang) {
  const locale = lang === 'pt' ? 'pt-BR' : 'en-GB';
  const nf = (o) => { const f = new Intl.NumberFormat(locale, o); return (x) => f.format(x); };
  const whole = nf({ maximumFractionDigits: 0 }), one = nf({ minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const two = nf({ minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const pc = '%';
  const t = (key, vars) => {
    const s = key.split('.').reduce((o, k) => o?.[k], STRINGS[lang]);
    if (s === undefined) { console.warn(`No text for "${key}"`); return key; }
    return vars && typeof s === 'string' ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k]) : s;
  };
  return {
    lang, locale, t,
    fmt: {
      int: whole, one,
      percent: (x) => whole(x * 100) + pc,
      share: (x) => (x > 0 && x < 0.00005 ? `<${two(0.01)}` : x < 0.01 ? two(x * 100) : one(x * 100)) + pc,
      colour: ({ hue, tone }) => (tone ? t(`tones.${tone}`).replace('{hue}', t(`hues.${hue}`)) : t(`hues.${hue}`)),
    },
  };
}
