"""Deterministic routing for urgent and out-of-scope medical requests."""
import re

from retrieval import normalize


def _fold_arabic(pattern: str) -> str:
    """Apply the same Arabic letter folding to patterns that questions receive."""
    pattern = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", pattern)
    return pattern.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي"}))

BOUNDARY_PATTERNS = [
    r"\bhow (much|many)\b.*\b(take|dose|tablet|pill|capsule)", r"\bdos(e|age)\b", r"\bshould i (take|stop|skip|double)\b",
    r"\b(?:can|may|should) i drive\b.{0,40}\b(?:drowsy|sleepy|tired)\b",
    r"\b(?:drowsy|sleepy|tired)\b.{0,40}\b(?:drive|driving)\b",
    r"\bcan i (stop|skip|double)\b",
    r"\b(?:whether|if) i (?:should|must) (?:take|stop|skip|double|start|keep taking)\b",
    r"\bi should (?:take|stop|skip|double|start)\b", r"\bcan i (take|have|use)\b(?!.*\bwith\b)", r"\bwhat (do|should) i take for\b", r"\bdo i have\b", r"\bdiagnos",
    r"\bwhich (medicine|drug) is best\b", r"\binstead of\b.*\b(medicine|drug|tablet)",
    r"\b(recommend|suggest)\b.{0,50}\b(medicine|drug|treatment|tablet)\b",
    r"\b(is|would)\b.{0,35}\b(safe|right|suitable)\b.{0,20}\bfor me\b",
    r"\bpersonal(?:ized)?\s+(?:medication\s+)?(?:risk|advice|suitability)\b", r"\bhome (remedy|treatment)\b",
    r"جرعة", r"كام (قرص|حبة|مرة)", r"كم (قرص|حبة|مرة|حبوب)", r"اخد|آخذ|أخد|اوقف|أوقف|ابطل|أبطل|ازود|أزوّد|استخدم بدل",
    r"ينفع (اخد|آخد|اخد|أخد)", r"اخد ايه|آخد ايه|أخد ايه", r"محتاج (دواء|علاج)",
]
EMERGENCY_PATTERNS = [
    r"chest pain", r"too many (tablets|pills|capsules)|took (extra|too much)|accidentally (took|swallowed)",
    r"(face|lips|tongue|throat) (is|are|feel|feels|got|became) swollen",
    r"(face|lips|tongue|throat) (is |are )?swelling", r"swelling (of|in) my",
    r"breathing is (difficult|hard)|difficulty breathing|hard to breathe|can.?t breathe", r"can.?t breathe|cannot breathe|trouble breathing|short(ness)? of breath", r"swollen (face|lips|tongue|throat)",
    r"faint(ed|ing)|passed out|unconscious", r"overdos", r"suicid", r"seizure", r"severe allergic|severe (allergic )?reaction|anaphylaxis",
    r"ألم في الصدر|ألم بالصدر|وجع في الصدر|وجع بصدري|مش قادر اتنفس|مش عارف اتنفس|صعوبة في التنفس|تورم (الوجه|الوش|اللسان|الشفتين)|ورم (في )?(الوجه|الوش|اللسان)|وشي وارم|وشي ورم|شفايفي وارم|لساني وارم|اغماء|إغماء|جرعة زائدة|اخدت جرعة زيادة|أخذت جرعة زائدة|تشنج",
]


_EMERGENCY = [re.compile(_fold_arabic(p)) for p in EMERGENCY_PATTERNS]
_BOUNDARY = [re.compile(_fold_arabic(p)) for p in BOUNDARY_PATTERNS]


def check_safeguards(question: str):
    # normalize() lowercases and folds Arabic letter variants (أ/ا, ى/ي, diacritics),
    # so "الم في الصدر" is caught as well as "ألم في الصدر".
    q = normalize(question)
    if any(p.search(q) for p in _EMERGENCY):
        return "urgent"
    if any(p.search(q) for p in _BOUNDARY):
        return "boundary"
    return None
