"""Corpus d'entraînement pour l'analyse de sentiment des avis sur les points de fraîcheur.

Il n'existe pas encore assez d'avis réels étiquetés dans la base HeatAlert. Le jeu
d'entraînement est donc construit à partir de fragments rédigés à la main (par aspect :
fraîcheur, propreté, accueil, affluence...) combinés aléatoirement.

Le jeu de TEST, lui, est composé d'avis complets écrits à la main et jamais générés
par les gabarits : la métrique rapportée mesure donc la généralisation à des phrases
nouvelles, pas la mémorisation des gabarits.
"""

from __future__ import annotations

import random
import unicodedata

LABELS = ["negatif", "neutre", "positif"]

# ─── Fragments par sentiment ────────────────────────────────────────────────

POSITIVE_FRAGMENTS = [
    # Fraîcheur / climatisation
    "il fait vraiment frais à l'intérieur",
    "la climatisation fonctionne parfaitement",
    "on respire enfin pendant la canicule",
    "beaucoup d'ombre sous les arbres",
    "l'endroit idéal pour échapper à la chaleur",
    "très agréable même à 45 degrés",
    "la fontaine rafraîchit bien",
    "l'eau de la piscine est fraîche et propre",
    "salle bien climatisée",
    "fraîcheur garantie toute la journée",
    # Propreté
    "les lieux sont très propres",
    "toilettes propres et bien entretenues",
    "endroit impeccable",
    "bien entretenu",
    # Accueil / personnel
    "le personnel est très accueillant",
    "accueil chaleureux et souriant",
    "les agents sont serviables",
    "on nous a offert de l'eau fraîche",
    "personnel attentionné avec les personnes âgées",
    # Accessibilité / pratique
    "accessible facilement en fauteuil roulant",
    "bien situé près de l'arrêt de bus",
    "horaires larges, ouvert tard le soir",
    "beaucoup de places assises",
    "parfait pour les enfants",
    "calme et reposant",
    "gratuit et bien organisé",
    "wifi disponible et chaises confortables",
    # Global
    "je recommande vivement",
    "excellent point de fraîcheur",
    "super endroit",
    "j'ai adoré",
    "vraiment génial",
    "très satisfait",
    "un vrai soulagement pour le quartier",
    "merci pour cette initiative",
    "top, rien à redire",
    "bahi barcha",
    "behi barcha, je reviendrai",
    "service au top",
    "une belle découverte",
    "très bonne expérience",
    "parfait",
]

NEGATIVE_FRAGMENTS = [
    # Fraîcheur / climatisation
    "la climatisation est en panne",
    "il fait aussi chaud qu'à l'extérieur",
    "aucune ombre, on étouffe",
    "la fontaine ne marche pas",
    "la clim ne fonctionne pas depuis des jours",
    "pas frais du tout",
    "on suffoque à l'intérieur",
    "ventilateurs cassés",
    "l'eau de la piscine est chaude et sale",
    # Propreté
    "c'est très sale",
    "toilettes dégoûtantes",
    "des déchets partout",
    "odeur insupportable",
    "mal entretenu",
    "plein de moustiques",
    # Accueil / personnel
    "personnel désagréable",
    "accueil froid et méprisant",
    "on nous a refusé l'entrée",
    "les agents sont impolis",
    "personne pour nous renseigner",
    # Accessibilité / pratique
    "fermé alors que c'était indiqué ouvert",
    "horaires jamais respectés",
    "impossible d'accéder en fauteuil roulant",
    "beaucoup trop de monde, aucune place",
    "pas une seule chaise pour s'asseoir",
    "trop bruyant",
    "dangereux pour les enfants",
    "très loin de tout, aucun transport",
    # Global
    "je ne recommande pas",
    "nul",
    "une honte",
    "une vraie déception",
    "à éviter absolument",
    "très mauvaise expérience",
    "inadmissible en pleine canicule",
    "perte de temps",
    "catastrophique",
    "mouch behi",
    "khayeb barcha",
    "plus jamais",
    "service déplorable",
    "rien ne fonctionne",
]

NEUTRAL_FRAGMENTS = [
    "endroit correct sans plus",
    "c'est moyen",
    "ni bien ni mal",
    "rien de spécial",
    "ça dépanne",
    "un peu frais mais pas beaucoup",
    "propreté acceptable",
    "le personnel est présent",
    "ouvert de 9h à 18h",
    "il y a un parking à côté",
    "assez fréquenté l'après-midi",
    "c'est un parc municipal",
    "la salle se trouve au premier étage",
    "j'y suis allé samedi",
    "il faut apporter sa bouteille d'eau",
    "quelques bancs disponibles",
    "climatisation normale",
    "conforme à la description",
    "passable",
    "c'est ok",
    "standard",
    "peut mieux faire",
    "pas mal mais il manque des chaises",
    "bien mais trop de monde le week-end",
    "frais le matin, plus chaud l'après-midi",
    "l'accueil est correct, la propreté moyenne",
    "c'est une bibliothèque, il faut rester silencieux",
    "première visite aujourd'hui",
    "endroit simple",
    "je ne sais pas encore quoi en penser",
    "ça va",
    "normal",
    "mitigé",
    "ça reste un point d'eau public",
]

OPENERS = {
    "positif": ["", "", "Franchement, ", "Vraiment, ", "Super : ", "Bravo, ", "Honnêtement "],
    "negatif": ["", "", "Franchement, ", "Malheureusement ", "Attention : ", "Déçu, ", "Honnêtement "],
    "neutre": ["", "", "Bon, ", "Alors, ", "Pour info : ", "Bref, "],
}

CLOSERS = {
    "positif": ["", "", ".", " !", " !!", " 👍", " merci", " je reviendrai"],
    "negatif": ["", "", ".", " !", " !!", " 👎", " dommage", " à revoir"],
    "neutre": ["", "", ".", "", " voilà", " sans plus"],
}

FRAGMENTS = {
    "positif": POSITIVE_FRAGMENTS,
    "negatif": NEGATIVE_FRAGMENTS,
    "neutre": NEUTRAL_FRAGMENTS,
}

# ─── Jeu de test écrit à la main (jamais généré) ────────────────────────────

HANDWRITTEN_TEST: list[tuple[str, str]] = [
    ("Nous sommes venus avec ma mère pendant la vague de chaleur, la salle était fraîche et les agents adorables.", "positif"),
    ("Endroit magnifique, plein d'arbres, on s'y sent bien même en août.", "positif"),
    ("Très bonne initiative de la municipalité, la clim est puissante.", "positif"),
    ("Les enfants ont adoré la fontaine, c'était parfait pour se rafraîchir.", "positif"),
    ("Accueil au top et eau fraîche offerte, merci beaucoup !", "positif"),
    ("Propre, calme, climatisé : que demander de plus ?", "positif"),
    ("Je viens tous les jours, c'est devenu mon refuge contre la chaleur.", "positif"),
    ("Superbe piscine, eau propre et maîtres-nageurs sympas.", "positif"),
    ("Bibliothèque fraîche et silencieuse, idéale pour travailler en été.", "positif"),
    ("Bahi barcha, l'ombre est agréable et il y a des bancs.", "positif"),
    ("Excellent accueil, accessible aux fauteuils roulants, bravo.", "positif"),
    ("Un vrai bonheur de trouver un endroit aussi frais dans le quartier.", "positif"),
    ("Très satisfait, le personnel nous a bien orientés.", "positif"),
    ("Génial pour les personnes âgées, beaucoup de chaises et la clim.", "positif"),
    ("Je recommande à tout le monde, c'est gratuit et très bien tenu.", "positif"),
    ("Clim en panne depuis une semaine, on crève de chaud à l'intérieur.", "negatif"),
    ("Toilettes immondes et poubelles qui débordent, inacceptable.", "negatif"),
    ("Le gardien nous a mal parlé et refusé l'accès, honteux.", "negatif"),
    ("Fermé à 14h alors que l'affiche dit 20h, j'ai fait le déplacement pour rien.", "negatif"),
    ("Aucun arbre, aucune ombre, ce n'est pas un point de fraîcheur.", "negatif"),
    ("La fontaine est à sec et le parc est sale.", "negatif"),
    ("Bondé, impossible de s'asseoir, et il fait très chaud.", "negatif"),
    ("Mouch behi, rien ne marche et personne ne s'en occupe.", "negatif"),
    ("Piscine sale, eau tiède, je ne reviendrai pas.", "negatif"),
    ("Pas accessible aux personnes handicapées, escaliers partout.", "negatif"),
    ("Très déçu, odeur horrible et moustiques en masse.", "negatif"),
    ("Le personnel est absent et la salle n'est pas climatisée du tout.", "negatif"),
    ("Mauvaise organisation, on attend dehors en plein soleil.", "negatif"),
    ("À fuir, c'est une catastrophe en pleine canicule.", "negatif"),
    ("Une honte de proposer ça comme refuge contre la chaleur.", "negatif"),
    ("Le parc est ouvert de 8h à 19h.", "neutre"),
    ("Il y a quelques bancs et une fontaine.", "neutre"),
    ("Endroit correct, sans plus, ça dépanne.", "neutre"),
    ("C'est moyen, un peu frais mais beaucoup de monde.", "neutre"),
    ("Je suis passé ce matin, rien de particulier à signaler.", "neutre"),
    ("La salle est au rez-de-chaussée de la maison de jeunes.", "neutre"),
    ("Climatisation normale, propreté acceptable.", "neutre"),
    ("Pas mal mais il faudrait plus de chaises.", "neutre"),
    ("Ça va, c'est un lieu public classique.", "neutre"),
    ("Frais le matin, plus chaud en fin de journée.", "neutre"),
    ("Conforme à ce qui est indiqué sur la carte.", "neutre"),
    ("Mitigé : bon accueil mais propreté moyenne.", "neutre"),
    ("Il faut prévoir sa propre bouteille d'eau.", "neutre"),
    ("Première visite, je verrai la prochaine fois.", "neutre"),
    ("Passable, peut mieux faire sur l'entretien.", "neutre"),
]


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


def _vary_case(text: str, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.15:
        return text.lower()
    if roll < 0.20:
        return text.upper()
    if roll < 0.35:
        return strip_accents(text)
    return text[:1].upper() + text[1:]


def generate_training_corpus(n_per_label: int = 900, seed: int = 42) -> list[tuple[str, str]]:
    """Construit des avis synthétiques équilibrés par combinaison de fragments."""
    rng = random.Random(seed)
    rows: list[tuple[str, str]] = []

    for label in LABELS:
        own = FRAGMENTS[label]
        for _ in range(n_per_label):
            k = rng.choices([1, 2, 3], weights=[0.45, 0.4, 0.15])[0]
            parts = rng.sample(own, k)

            # Un avis neutre mélange souvent un point positif et un point négatif.
            if label == "neutre" and rng.random() < 0.25:
                parts = [rng.choice(POSITIVE_FRAGMENTS), "mais", rng.choice(NEGATIVE_FRAGMENTS)]
                text = " ".join(parts)
            else:
                text = rng.choice([", ", ". ", " et ", " "]).join(parts)

            text = rng.choice(OPENERS[label]) + text + rng.choice(CLOSERS[label])
            rows.append((_vary_case(text, rng), label))

    rng.shuffle(rows)
    return rows
