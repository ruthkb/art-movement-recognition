"""The 2015 movement labels (as written in the 2015 spreadsheet), English names and zero-shot prompts."""

ENGLISH = {
    "1 - Pre_historia": "Prehistory", "2 - Antiga": "Antiquity", "3 - Gotico": "Gothic",
    "4 - Renascimento": "Renaissance", "5 - Chinesa Moderna": "Chinese Modern", "6 - Maneirismo": "Mannerism",
    "7 - Barroco": "Baroque", "8 - Rococo": "Rococo", "9 - Neoclassicismo": "Neoclassicism",
    "10 - Romantismo": "Romanticism", "11 - Realismo": "Realism", "12 - Impressionismo": "Impressionism",
    "13 - Simbolismo": "Symbolism", "14 - Pos Impressionismo": "Post-Impressionism",
    "15 - Neoimpressionismo": "Neo-Impressionism", "16 - Art Nouveau": "Art Nouveau",
    "17 - Vanguarda Russa": "Russian Avant-garde", "18 - Fauvismo": "Fauvism", "19 - Expressionismo": "Expressionism",
    "20 - Cubismo": "Cubism", "21 - Futurismo": "Futurism", "22 - Dadaismo": "Dada", "23 - De Stijil": "De Stijl",
    "24 - Surrealismo": "Surrealism", "25 - Expressionismo abstrato": "Abstract Expressionism",
    "26 - Pop Art": "Pop Art", "27 - Op Art": "Op Art", "28 - Grafite": "Graffiti", "29 - Hiper-realismo": "Hyperrealism",
}

# Zero-shot prompts: a few phrasings per movement; scores are averaged over them.
# Movements that are periods or media, not painting styles, get their own wording.
SPECIAL = {
    "1 - Pre_historia": ["prehistoric cave painting", "prehistoric rock art", "a photo of ancient rock paintings"],
    "2 - Antiga": ["ancient art from antiquity", "an ancient Egyptian, Greek or Roman artwork",
                   "a museum photo of an ancient artifact"],
    "17 - Vanguarda Russa": ["Russian avant-garde art", "a suprematist painting", "a constructivist artwork"],
    "15 - Neoimpressionismo": ["a Neo-Impressionist painting", "a pointillist painting", "a painting made of small dots of colour"],
    "28 - Grafite": ["graffiti", "street art graffiti on a wall", "a photo of graffiti"],
}
TEMPLATES = ["a {} painting", "an artwork in the style of {}", "{} art"]


def prompts(movement: str) -> list[str]:
    return SPECIAL.get(movement) or [t.format(ENGLISH[movement]) for t in TEMPLATES]


def order(m: str) -> int:
    return int(m.split(" - ")[0])
