"""WikiArt's style labels -> the 29 movements of 2015.

The two label different things: in 2015 (and in the open set) a work takes the movement of its
artist; WikiArt labels each work. Only styles that are the movement, or a branch of it that art
history files under it, are mapped. The rest (Ukiyo-e, Naive Art, Art Deco, Colour Field ...)
keep their own label and stay outside the 29.
"""

STYLES = {
    "3 - Gotico": ["Gothic", "International Gothic", "Proto Renaissance"],
    "4 - Renascimento": ["Early Renaissance", "High Renaissance", "Northern Renaissance", "Renaissance"],
    "5 - Chinesa Moderna": [],  # Ming painters: taken by artist, see CHINESE_2015
    "6 - Maneirismo": ["Mannerism (Late Renaissance)"],
    "7 - Barroco": ["Baroque", "Tenebrism"],
    "8 - Rococo": ["Rococo"],
    "9 - Neoclassicismo": ["Neoclassicism"],
    "10 - Romantismo": ["Romanticism"],
    "11 - Realismo": ["Realism"],
    "12 - Impressionismo": ["Impressionism"],
    "13 - Simbolismo": ["Symbolism"],
    "14 - Pos Impressionismo": ["Post-Impressionism", "Cloisonnism", "Synthetism"],
    "15 - Neoimpressionismo": ["Pointillism", "Divisionism"],
    "16 - Art Nouveau": ["Art Nouveau (Modern)", "Modernismo"],
    "17 - Vanguarda Russa": ["Suprematism", "Constructivism", "Cubo-Futurism", "Rayonism"],
    "18 - Fauvismo": ["Fauvism"],
    "19 - Expressionismo": ["Expressionism"],
    "20 - Cubismo": ["Cubism", "Analytical Cubism", "Synthetic Cubism", "Mechanistic Cubism", "Tubism", "Orphism"],
    "21 - Futurismo": ["Futurism"],
    "22 - Dadaismo": ["Dada"],
    "23 - De Stijil": ["Neoplasticism"],
    "24 - Surrealismo": ["Surrealism"],
    "25 - Expressionismo abstrato": ["Abstract Expressionism", "Action painting"],
    "26 - Pop Art": ["Pop Art"],
    "27 - Op Art": ["Op Art"],
    "28 - Grafite": ["Street art"],
    "29 - Hiper-realismo": ["Hyper-Realism", "Photorealism"],
}
CHINESE_2015 = ("dong qichang", "qiu ying", "wen zhengming")

MOVEMENT = {s: m for m, ss in STYLES.items() for s in ss}


def movement(style: str, artist: str) -> str:
    """The 2015 movement of a WikiArt work, or "" when it belongs to none of the 29."""
    if artist.strip().lower() in CHINESE_2015:
        return "5 - Chinesa Moderna"
    return MOVEMENT.get(style, "")
