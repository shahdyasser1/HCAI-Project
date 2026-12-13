"""Lightweight multilingual lexical retrieval for short medicine leaflets."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "of", "in", "on", "to", "and", "or", "it", "this", "that", "with",
    "for", "i", "my", "me", "do", "does", "what", "how", "can", "if", "you", "your", "be", "have", "not", "any",
    "ما", "ماذا", "هل", "هو", "هي", "في", "من", "على", "عن", "الى", "إلى", "و", "أو", "انا", "أنا", "ده", "دي", "دا",
    "ايه", "إيه", "يعني", "مع", "ال", "لل", "بال", "هذا", "هذه", "الذي", "التي", "ممكن", "لو", "كان", "كانت",
}
SYNONYMS = {
    "examplamine": {"examplamine", "اكسبلامين", "اكسابلامين"},
    "side effect": {"side", "effect", "effects", "adverse", "reaction", "reactions", "جانبي", "جانبية", "الاثار", "الآثار", "اثار", "اعراض", "أعراض"},
    "warning": {"warning", "warnings", "تحذير", "تحذيرات", "خطر", "مخاطر"},
    "interaction": {"interaction", "interactions", "interact", "تداخل", "تداخلات", "يتفاعل", "يتعارض"},
    "drowsiness": {"drowsiness", "drowsy", "sleepy", "نعاس", "النعاس", "ينعس", "منوم"},
    "contraindication": {"contraindicated", "contraindication", "ممنوع", "يمنع", "محظور", "مضاد", "استطباب"},
    "mao_inhibitor": {"inhibitor", "inhibitors", "مثبط", "مثبطات", "تثبيط", "mao"},
    "storage": {"store", "storage", "تخزين", "احفظ", "حفظ"},
    "ingredients": {"ingredient", "ingredients", "مكون", "مكونات", "المكونات"},
    "pregnancy": {"pregnant", "pregnancy", "حامل", "الحمل", "رضاعة", "الرضاعة", "breastfeeding"},
}
TOKEN_TO_CONCEPT = {term: concept for concept, terms in SYNONYMS.items() for term in terms}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    return text.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي"}))


def tokens(text: str) -> list[str]:
    output = []
    for word in re.findall(r"[\w]+", normalize(text)):
        if word.startswith("ال") and len(word) > 4:
            word = word[2:]
        if len(word) > 1 and word not in STOPWORDS:
            output.append(word)
    return output


def _expanded(words: list[str]) -> set[str]:
    expanded = set(words)
    expanded.update(TOKEN_TO_CONCEPT[word] for word in words if word in TOKEN_TO_CONCEPT)
    return expanded


SECTION_INTENTS = (
    ("side effects", re.compile(r"side effects?|adverse reactions?|unwanted effects?", re.I)),
    ("warnings", re.compile(r"warnings?|precautions?|before taking|before using", re.I)),
    ("contraindications", re.compile(r"who should not|do not take|must not take|contraindicat", re.I)),
    ("interactions", re.compile(r"interactions?|other medicines|other medicinal products", re.I)),
    ("pregnancy", re.compile(r"pregnan|breast.?feed|lactation|fertility", re.I)),
    ("ingredients", re.compile(r"ingredients?|active substance|active ingredient|what .+ contains", re.I)),
    ("storage", re.compile(r"stor(?:e|age)|expiry date|use.by date", re.I)),
    ("children", re.compile(r"children|adolescents|under \d+|age restriction", re.I)),
    ("administration", re.compile(r"how to (?:take|use)|administ(?:er|ration)|injection|infusion|supplied", re.I)),
    ("purpose", re.compile(
        r"what\s+(?:is|are)\s+(?:(?:this|that|it|the medicine)\s+)?(?:used\s+)?for\b"
        r"|what\s+does\s+(?:it|this|that|the medicine)\s+do\b"
        r"|what\s+.+\s+for\b|what .+ (?:used for|treat)|indication|purpose",
        re.I,
    )),
    ("driving", re.compile(r"driv(?:e|ing)|drows|sleepiness|alertness|operate machinery", re.I)),
)


def _section_intents(question: str) -> set[str]:
    return {name for name, pattern in SECTION_INTENTS if pattern.search(question)}


def retrieve(question: str, chunks: list[dict], k: int = 3) -> list[dict]:
    """Rank chunks by lexical overlap and boost headings matching the question intent."""
    query = _expanded(tokens(question))
    intents = _section_intents(question)
    if not chunks or (not query and not intents):
        return []
    corpus = [_expanded(tokens(f"{chunk.get('section', '')} {chunk.get('text', '')}")) for chunk in chunks]
    document_frequency = Counter(term for terms in corpus for term in terms)
    avg_len = sum(map(len, corpus)) / max(1, len(corpus))
    scored = []
    for chunk, terms in zip(chunks, corpus):
        length = max(1, len(terms))
        score = 0.0
        for term in query & terms:
            df = document_frequency[term]
            idf = math.log(1 + (len(corpus) - df + 0.5) / (df + 0.5))
            tf = 1 + sum(1 for token in tokens(f"{chunk.get('section', '')} {chunk.get('text', '')}") if token == term)
            score += idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * length / max(1, avg_len)))
        heading = normalize(str(chunk.get("section", "")))
        for intent in intents:
            if intent == "side effects" and re.search(r"reporting of side effects", heading):
                continue
            if intent == "children" and re.search(r"children|adolescents|paediatric|pediatric", heading):
                score += 5.0
            elif intent == "contraindications" and re.search(r"do not take|contraindicat|before you take", heading):
                score += 5.0
            elif intent == "side effects" and re.search(r"side effects?|adverse reactions?", heading):
                score += 5.0
            elif intent == "warnings" and re.search(
                r"warnings?|precautions?|what you need to know|before you take|do not take|hypersensitivity|important",
                heading,
            ):
                score += 5.0
            elif intent == "interactions" and re.search(r"interactions?|other medicines|other medicinal products", heading):
                score += 5.0
            elif intent == "pregnancy" and re.search(r"pregnan|breast.?feed|lactation|fertility", heading):
                score += 5.0
            elif intent == "ingredients" and re.search(r"ingredients?|active substance|what .+ contains", heading):
                score += 5.0
            elif intent == "storage" and re.search(r"stor(?:e|age)|expiry date|use.by date", heading):
                score += 5.0
            elif intent == "administration" and re.search(r"how to (?:take|use)|administ(?:er|ration)|injection|infusion", heading):
                score += 5.0
            elif intent == "purpose" and re.search(r"what .+ (?:used )?for|what .+ treat|indication", heading):
                score += 5.0
            elif intent == "driving" and re.search(r"driv(?:e|ing)|drows|sleepiness|alertness|machinery", heading):
                score += 5.0
        if "purpose" in intents and re.search(
            r"\b(?:used to treat|used for|indicated for|treatment of|relieve[sd]?)\b",
            str(chunk.get("text", "")),
            re.I,
        ):
            score += 3.0
        if score:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in scored[:k]]
