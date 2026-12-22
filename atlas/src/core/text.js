// All interface text, in Portuguese and English. Keys are shared; rooms add theirs under their id.

const PT = {
  title: 'Atlas cromático',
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
    more: 'Mais em {m}',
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
  origin: {
    show: 'Mostrar', views: { 2015: '2015', both: '2015 e 2026', works: 'Obra por obra', story: 'De lá até aqui' },
    movement: 'Movimento', everyWork: 'Todas as obras', allColours: 'Mostrar todas as cores', allBack: 'Todas as cores de volta.',
    lead: {
      2015: 'Em 2015, um trabalho de graduação da UFMG reduziu cada uma de {n} obras a uma cor só, a média dos seus pixels. Este é o gráfico que saiu dali. Cada faixa é uma cor, e a espessura é a parte das obras do movimento que ficou com ela.',
      both: 'As imagens de 2015 se perderam. Em 2026 a base foi refeita com os mesmos artistas, em fontes de licença aberta: {works} obras em {shared} dos {all} movimentos. O de 2026 é mais cinzento, mas parte disso pode ser falha do arquivo de 2015: seis tons acinzentados, comuns em 2026, não constam nele.',
      works: 'O outro gráfico de 2015 punha cada obra no lugar da sua cor média. Com {n} miniaturas, era pesado demais para o navegador: a página se perdeu e só restou uma captura de tela. O que se vê aqui é de 2026, com outras imagens e os mesmos eixos.',
      story: 'De 2015 restaram dois relatórios, duas planilhas, a página do gráfico com seus dados e o código de outra disciplina, que serviu de base. As imagens e o código da classificação se perderam. O que aparece aqui como 2026 foi refeito.',
    },
    data2015: 'Dados originais, sem alteração. Desenho refeito em 2026, com a mesma curva e a mesma ordem das cores.',
    data2015Scaled: 'Dados originais, reescalados para cada movimento somar 100%.',
    data2026: 'Base refeita, {works} obras.',
    redrawn: 'Redesenho com a base refeita. Não é o gráfico de 2015, que se perdeu.',
    figure: {
      2015: 'Gráfico de faixas com os dados de 2015: a parte das obras por cor em {all} movimentos. As setas percorrem movimentos e cores, Enter isola uma cor, Esc traz todas de volta. A lista de cores traz os números do movimento escolhido.',
      both: 'Dois gráficos de faixas, 2015 e 2026, com {shared} movimentos em comum. As setas percorrem movimentos e cores, Enter isola uma cor nos dois, Esc traz todas de volta. As listas de cores trazem os números do movimento escolhido.',
      works: 'Gráfico de pontos de 2026: {works} obras por luminância e vermelho da cor média. As setas para os lados trocam o movimento em destaque. O quadro traz os números.',
      story: '',
    },
    notes: {
      2015: [
        'Os números são os do arquivo de 2015. Neles, as partes de um movimento somam de {least} a {most}, e não 100%: por isso a altura total varia. Como foram normalizadas, não ficou registrado. O zero foi gravado como 0,1%, então toda cor passa por todos os movimentos.',
        'A paleta tem 512 cores, e {used} aparecem no arquivo. O relatório da época fala em 141. Os movimentos estão em ordem histórica, a distâncias iguais: não é uma escala de tempo.',
        'Os nomes em itálico não voltaram em 2026. De sete movimentos, quase todas as obras ainda têm direito autoral. Os outros quatro (arte chinesa moderna, Neoclassicismo, Simbolismo e Art nouveau) já tinham saído da classificação em 2015.',
      ],
      both: [
        'A cor é calculada do mesmo jeito nos dois. A lista de cores, a ordem (do escuro ao claro) e a escala também são as mesmas.',
        'Os seis tons que faltam somam {lost} das obras de 2026, e cores vizinhas deles são comuns em 2015. O relatório de 2015 fala em 141 cores e o arquivo tem {used}. Provavelmente se perderam na exportação, mas não há como confirmar.',
        'A saturação média é 0,41 em 2015 e 0,25 em 2026, ou 0,30 contando só as cores que o arquivo de 2015 tem. As fotos também são outras: em 2015, parte veio da busca de imagens do Google.',
        'De 2026 ficaram fora 642 fotos que mostram parede, sala ou pessoas em volta da obra.',
      ],
      works: [
        'Luminância é 0,299 do vermelho, 0,587 do verde e 0,114 do azul, de 0 a 255, como em 2015. O vermelho entra na conta, então parte da diagonal é aritmética.',
        'Um cinza tem o mesmo tanto de vermelho e de luminância e cai na linha tracejada. Acima dela, a obra é mais avermelhada que um cinza de mesma luminância.',
        'A cor média é da imagem inteira, com moldura e fundo quando aparecem.',
      ],
      story: [
        'Os números de 2015 são os do relatório e não podem ser refeitos: os dados se perderam. Os de 2026 vêm de outro teste e aparecem à parte.',
        'O relatório também não diz se as imagens de validação foram usadas para ajustar o modelo, o que deixaria os 66,4% otimistas.',
      ],
    },
    commonest: '{who} em {year}: as {n} cores mais comuns somam {sum}',
    alone: '{who} em {year}: {colour} ({hex}), {v}',
    upTo: 'até {v}', noRow: 'fora do arquivo', in: 'em {year}',
    across: 'Luminância', up: 'Vermelho', greys: 'cinzas',
    works: 'Obras', medianLuminance: 'Luminância mediana', medianRed: 'Vermelho mediano', redder: 'Acima da linha dos cinzas',
    dot: 'luminância {lum}, vermelho {red}',
    story: {
      then: '2015, segundo o relatório',
      thenText: 'Reconhecer, entre 25 movimentos, o de cada obra. Acertos em 1.000 imagens de validação:',
      bic: 'Só cor (BIC)', unser: 'Só textura (Unser)', v1: 'Voto de cinco modelos de cor (V1)', v2: 'O mesmo voto; sem maioria, decide um modelo de cor e textura (V2)',
      thenPair: 'Entre dois movimentos muito diferentes, a cor acertou {pair}. É outro teste, mais fácil, e o relatório não diz qual era o par.',
      again: '2026, refeito',
      againText: 'O mesmo método, reescrito a partir dos relatórios, acertou {v2} com o voto V2.',
      againWhy: 'O teste é outro: 18 movimentos em vez de 25, outras imagens e outra divisão entre treino e validação. Por isso esse número não desmente os {reported} de 2015. Também não os confirma.',
      tells: 'O que a cor média conta',
      tellsText: 'O quase preto ({hex}) recua do Realismo para o Impressionismo nas duas coletas. Em 2015, já reescalado, de {a15} para {b15} das obras. Em 2026, de {a26} para {b26}.',
      see: 'Ver essa cor nos dois gráficos',
      hides: 'O que ela esconde',
      halves: 'Metade amarelo, metade azul', mean: 'A média das duas: cinza',
      hidesText: 'Metade amarelo e metade azul dão este cinza, o mesmo de uma tela toda cinza. As outras salas partem daí:',
      to: {
        cloud: 'conta todas as cores de um movimento, pixel a pixel.', galaxy: 'aproxima as obras pelas cores ou pelo que elas mostram.',
        harmony: 'procura as cores que aparecem juntas.', elements: 'separa a cor do céu, da vegetação e da pele.',
      },
    },
  },
};

const EN = {
  title: 'Atlas cromático',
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
    more: 'More in {m}',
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
  origin: {
    show: 'Show', views: { 2015: '2015', both: '2015 and 2026', works: 'Work by work', story: 'From then to now' },
    movement: 'Movement', everyWork: 'All works', allColours: 'Show all colours', allBack: 'All colours are back.',
    lead: {
      2015: 'In 2015, an undergraduate project at UFMG, in Brazil, reduced each of {n} works to a single colour, the mean of its pixels. This is the chart that came out of it. Each stream is a colour, and its thickness is the share of the movement’s works that got it.',
      both: 'The 2015 images are lost. In 2026 the collection was rebuilt with the same artists, from openly licensed sources: {works} works in {shared} of the {all} movements. 2026 is greyer, but part of that may be a fault in the 2015 file: six greyish tones, common in 2026, are not in it at all.',
      works: 'The other 2015 chart put each work at the place of its mean colour. With {n} thumbnails it was too heavy for the browser: the page is lost and only a screenshot remains. What you see here is from 2026, with other images and the same axes.',
      story: 'What remains of 2015: two reports, two spreadsheets, the page of the chart with its data, and code from another course that it was built on. The images and the classification code are lost. What appears here as 2026 was redone.',
    },
    data2015: 'Original data, unchanged. Drawn again in 2026, with the same curve and the same order of colours.',
    data2015Scaled: 'Original data, rescaled so that each movement adds up to 100%.',
    data2026: 'Rebuilt collection, {works} works.',
    redrawn: 'Redrawn from the rebuilt collection. This is not the 2015 chart, which is lost.',
    figure: {
      2015: 'Streamgraph of the 2015 data: share of works per colour in {all} movements. Arrows go through movements and colours, Enter isolates a colour, Escape brings them all back. The list of colours has the numbers of the chosen movement.',
      both: 'Two streamgraphs, 2015 and 2026, with {shared} movements in common. Arrows go through movements and colours, Enter isolates a colour in both, Escape brings them all back. The lists of colours have the numbers of the chosen movement.',
      works: 'Scatterplot of 2026: {works} works by the luminance and the red of their mean colour. Left and right arrows change the movement brought forward. The panel has the numbers.',
      story: '',
    },
    notes: {
      2015: [
        'The numbers are those of the 2015 file. In it, the shares of a movement add up to between {least} and {most}, not 100%: that is why the total height varies. How they were normalised is not recorded. Zero was written as 0.1%, so every colour runs through every movement.',
        'The palette has 512 colours, and {used} appear in the file. The report of the time counts 141. Movements are in historical order, evenly spaced: it is not a time scale.',
        'The names in italics did not come back in 2026. For seven movements, almost all works are still in copyright. The other four (Chinese Modern, Neoclassicism, Symbolism and Art Nouveau) had already been dropped from the classification in 2015.',
      ],
      both: [
        'Colour is computed the same way in both. The list of colours, its order (dark to light) and the scale are the same too.',
        'The six missing tones make up {lost} of the 2026 works, and colours next to them are common in 2015. The 2015 report counts 141 colours and the file has {used}. They were probably lost in the export, but there is no way to confirm it.',
        'Mean saturation is 0.41 in 2015 and 0.25 in 2026, or 0.30 counting only the colours the 2015 file has. The photographs differ too: in 2015, some came from Google image search.',
        'For 2026, 642 photographs that show a wall, a room or people around the work were left out.',
      ],
      works: [
        'Luminance is 0.299 of red, 0.587 of green and 0.114 of blue, from 0 to 255, as in 2015. Red is part of the sum, so some of the diagonal is arithmetic.',
        'A grey has as much red as luminance and falls on the dashed line. Above it, a work is redder than a grey of the same luminance.',
        'The mean colour is of the whole image, with frame and background where they show.',
      ],
      story: [
        'The 2015 numbers are those of the report and cannot be run again: the data is lost. Those of 2026 come from another test and are kept apart.',
        'The report does not say either whether the validation images were used to tune the model, which would make the 66.4% optimistic.',
      ],
    },
    commonest: '{who} in {year}: the {n} commonest colours add up to {sum}',
    alone: '{who} in {year}: {colour} ({hex}), {v}',
    upTo: 'up to {v}', noRow: 'not in the file', in: 'in {year}',
    across: 'Luminance', up: 'Red', greys: 'greys',
    works: 'Works', medianLuminance: 'Median luminance', medianRed: 'Median red', redder: 'Above the line of greys',
    dot: 'luminance {lum}, red {red}',
    story: {
      then: '2015, as reported',
      thenText: 'Recognise each work’s movement among 25. Correct answers on 1,000 validation images:',
      bic: 'Colour alone (BIC)', unser: 'Texture alone (Unser)', v1: 'Vote of five colour models (V1)', v2: 'The same vote; without a majority, a model of colour and texture decides (V2)',
      thenPair: 'Between two very different movements, colour got {pair} right. That is another, easier test, and the report does not name the pair.',
      again: '2026, redone',
      againText: 'The same method, written again from the reports, got {v2} right with the V2 vote.',
      againWhy: 'The test is another one: 18 movements instead of 25, other images, and another split between training and validation. So this number does not disprove the {reported} of 2015. It does not confirm it either.',
      tells: 'What the mean colour tells',
      tellsText: 'Near-black ({hex}) recedes from Realism to Impressionism in both collections. In 2015, rescaled, from {a15} to {b15} of the works. In 2026, from {a26} to {b26}.',
      see: 'See this colour in both charts',
      hides: 'What it hides',
      halves: 'Half yellow, half blue', mean: 'The mean of the two: grey',
      hidesText: 'Half yellow and half blue give this grey, the same as a canvas that is grey all over. The other rooms start from there:',
      to: {
        cloud: 'counts every colour of a movement, pixel by pixel.', galaxy: 'brings works together by their colours or by what they show.',
        harmony: 'looks for the colours that appear together.', elements: 'separates the colour of sky, vegetation and skin.',
      },
    },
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
