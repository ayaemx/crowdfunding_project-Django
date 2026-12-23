"""Campaign search that understands causes, not just exact words. No AI needed.

"medical", "doctor", "helth" and "علاج" all lead to Health. Words that name a cause pick the
category; every other word (a place, "children") only decides the order. Campaigns that
share nothing but filler words with the request are never returned.
"""

import re
from difflib import get_close_matches

from projects.api_views import base_queryset

# Category slug -> words people use for it (English, then Arabic without "ال")
CAUSES = {
    "education": "education educational educate school classroom class student pupil teacher teaching learn learning "
    "study university college tuition literacy reading book library coding course lesson training scholarship "
    "تعليم مدرسه مدارس طالب طلاب كتب كتاب دراسه جامعه معلم",
    "health": "health healthcare medical medicine medication doctor nurse hospital clinic surgery operation treatment "
    "patient sick sickness ill illness disease cancer kidney dialysis heart eye glasses dental dentist therapy "
    "disability wheelchair ambulance vaccine "
    "صحه طبي طبيه طب علاج دواء ادويه مستشفي مستشفيات دكتور مريض مرضي مرض عمليه عياده نظاره",
    "water": "water well filter thirsty thirst drinking sanitation plumbing pump مياه مويه ميه بئر ابار فلتر شرب",
    "food-relief": "food meal hungry hunger feed feeding eat groceries grocery nutrition kitchen cook cooking iftar ramadan relief "
    "emergency اكل طعام وجبه وجبات جوع افطار رمضان اغاثه غذاء",
    "shelter": "shelter home house housing homeless roof blanket winter rent flood rebuild refugee "
    "ماوي سكن بيت بيوت منزل سقف بطاطين شتاء",
    "small-business": "business shop store workshop job work income craft sewing farm farmer farming agriculture "
    "entrepreneur livelihood bakery trade loan مشروع مشاريع محل ورشه شغل عمل دخل فلاح مزارع خياطه مخبز",
    "community": "community neighbourhood neighborhood park garden playground volunteer youth sport culture art "
    "environment tree street مجتمع حديقه شباب تطوع رياضه بيئه",
}
SAME = {"children": "child", "kid": "child", "kids": "child", "childrens": "child", "schoolchildren": "child",
        "اطفال": "child", "طفل": "child", "women": "woman", "mothers": "woman", "mother": "woman", "mum": "woman", "mom": "woman",
        "نساء": "woman", "families": "family"}  # fmt: skip
FILLER = set(
    "a an the to for of in on at and or but with from that this these those is are be was it its i me my we our us you your "
    "want need would like love help support find show give donate please can could something some any someone people person "
    "campaign campaigns cause causes project projects almost nearly close goal ending soon urgent last care who what where "
    "near me more most very funded fund money small big new old clean free محتاج عايز عايزه اريد ابحث عن في من علي الي مساعده حمله حملات تبرع".split()
)


def normalise(text):
    text = text.lower().replace("’", "'").replace("'s", "")
    text = re.sub(r"[\u064b-\u0652\u0640]", "", text)  # Arabic vowel marks and stretching
    text = re.sub("[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.findall(r"[^\W_]+", text)


def root(word):
    if word in SAME:
        return SAME[word]
    if re.match(r"[ا-ي]", word):
        return re.sub(r"^(وال|بال|لل|ال)(?=..)", "", word)
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ing") and len(word) > 5:
        word = word[:-3]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


CAUSE_OF = {}
for _slug, _words in CAUSES.items():
    for _word in _words.split():
        CAUSE_OF.setdefault(SAME.get(_word) or root(_word), _slug)
        CAUSE_OF.setdefault(root(root(_word)), _slug)


def roots(text):
    return {root(w) for w in normalise(text)}


def understand(message, known_words=()):
    """The meaningful words in a request (typos corrected) and the causes they name."""
    vocabulary = {w for words in CAUSES.values() for w in words.split()} | set(SAME) | set(known_words)
    vocabulary_roots = {root(w) for w in vocabulary}
    words = []
    for raw in normalise(message):
        word = root(raw)
        if len(raw) < 2 or raw in FILLER or word in FILLER:
            continue
        if word not in vocabulary_roots and len(raw) >= 4:
            close = get_close_matches(raw, vocabulary, n=1, cutoff=0.8)
            word = SAME.get(close[0]) or root(close[0]) if close else word
        if word not in words:
            words.append(word)
    causes = []
    for word in words:
        if (slug := CAUSE_OF.get(word)) and slug not in causes:
            causes.append(slug)
    return words, causes


def search(message="", *, categories=(), order="", limit=12):
    """Return (campaigns, causes understood). `categories` limits results to those causes."""
    running = base_queryset().running()
    if categories:
        running = running.filter(category__slug__in=categories)
    running = list(running.order_by("-backers", "-created_at")[:500])
    fields = {
        p.id: (
            roots(p.title),
            {r for t in p.tags.all() for r in roots(t.name)},
            roots(p.summary),
            roots(p.details),
        )
        for p in running
    }
    known = {w for p in running for w in normalise(f"{p.title} {p.summary} {' '.join(t.name for t in p.tags.all())}")}
    words, causes = understand(message, known)
    cause_words = {w for w in words if w in CAUSE_OF}

    def score(project):
        title, tags, summary, details = fields[project.id]
        slug = project.category.slug if project.category else ""
        points = 6 if slug in causes else 0
        hits = 0
        for word in words:
            value = 5 * (word in title) + 4 * (word in tags) + 3 * (word in summary)
            if value and (word in cause_words or not cause_words):
                hits += 1
            points += value + (word in details)
        return points, bool(hits) or slug in causes

    if not words:
        # Only filler ("something almost funded"), or a cause picked from the list.
        found = running if categories or order else []
    else:
        scored = [(score(p), p) for p in running]
        found = [(points, p) for (points, relevant), p in scored if relevant]
        if not found:
            # Last resort: the story. Skip words that appear in most stories; they say nothing.
            rare = [w for w in words if 0 < sum(w in fields[p.id][3] for p in running) <= max(1, len(running) // 3)]
            found = [(sum(w in fields[p.id][3] for w in rare), p) for p in running if any(w in fields[p.id][3] for w in rare)]
        found = [p for _, p in sorted(found, key=lambda pair: -pair[0])]

    if order == "nearly_funded":
        found = sorted((p for p in found if p.funded_ratio < 1), key=lambda p: -p.funded_ratio)
    elif order == "ending":
        found.sort(key=lambda p: p.end_time)
    return found[:limit], causes
