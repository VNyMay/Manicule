import re
import unicodedata
from typing import NamedTuple

RANGES = {
    "arabic": ((0x0620, 0x064A), (0x066E, 0x06D3), (0x06FA, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)),
    "hebrew": ((0x05D0, 0x05EA),),
    "greek": ((0x0370, 0x03FF),),
    "cyrillic": ((0x0400, 0x04FF),),
    "devanagari": ((0x0900, 0x097F),),
}
ALPHABETS = {
    "latin": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "arabic": "ابتثجحخدذرزسشصضطظعغفقكلمنهوي",
    "hebrew": "אבגדהוזחטיכלמנסעפצקרשת",
    "greek": "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ",
    "cyrillic": "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЭЮЯ",
    "devanagari": "अआइईउऊएऐओऔकखगघचछजझटठडढणतथदधनपफबभमयरलवशषसह",
}
ORDINALS = {
    "latin": "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "arabic": ["أ", "ب", "ج", "د", "هـ", "و", "ز", "ح", "ط", "ي", "ك", "ل", "م", "ن", "س", "ع", "ف", "ص", "ق", "ر", "ش", "ت", "ث", "خ", "ذ", "ض", "ظ", "غ"],
    "hebrew": "אבגדהוזחטיכלמנסעפצקרשת",
    "greek": "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ",
    "cyrillic": "АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЭЮЯ",
    "devanagari": "कखगघङचछजझञटठडढणतथदधनपफबभम",
}
RTL = {"arabic", "hebrew"}
LANG_SCRIPT = {"ar": "arabic", "fa": "arabic", "ur": "arabic", "ps": "arabic", "he": "hebrew", "yi": "hebrew", "el": "greek", "ru": "cyrillic", "uk": "cyrillic", "bg": "cyrillic", "sr": "cyrillic", "mk": "cyrillic", "hi": "devanagari", "mr": "devanagari", "ne": "devanagari"}
EASTERN = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
PERSIAN = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
TATWEEL = "\u0640"
FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ء": ""})
SETTING = re.compile(r"^\s*[\w-]+\s*:")
TERMS = {
    "ar": {
        "Across": "أفقيًا",
        "Down": "عموديًا",
        "word": "كلمة",
        "words": "كلمات",
        "Start": "البداية",
        "Finish": "النهاية",
        "Name": "الاسم",
        "Date": "التاريخ",
        "Class": "الصف",
        "Score": "الدرجة",
        "Total": "المجموع",
        "Answer": "الإجابة",
        "Answers": "الإجابات",
        "True": "صح",
        "False": "خطأ",
        "Yes": "نعم",
        "No": "لا",
        "Free": "مجاني",
        "Card": "بطاقة",
        "Mark": "الدرجة",
        "Marks": "الدرجات",
        "Question": "السؤال",
        "Signature": "التوقيع",
        "Notes": "ملاحظات",
        "Total marks": "مجموع الدرجات",
        "Strongly disagree": "لا أوافق بشدة",
        "Disagree": "لا أوافق",
        "Neutral": "محايد",
        "Agree": "أوافق",
        "Strongly agree": "أوافق بشدة",
        "Never": "أبدًا",
        "Rarely": "نادرًا",
        "Sometimes": "أحيانًا",
        "Often": "غالبًا",
        "Always": "دائمًا",
        "Poor": "ضعيف",
        "Fair": "مقبول",
        "Good": "جيد",
        "Very good": "جيد جدًا",
        "Excellent": "ممتاز",
        "leftover": "متبقية",
        "Very dissatisfied": "غير راضٍ إطلاقًا",
        "Dissatisfied": "غير راضٍ",
        "Satisfied": "راضٍ",
        "Very satisfied": "راضٍ جدًا",
        "Not sure": "غير متأكد",
        "For office use only": "للاستخدام الرسمي فقط",
        "Not yet": "ليس بعد",
        "Nearly": "تقريبًا",
        "Got it": "أتقنته",
        "Out of": "من",
        "Front": "مقدمة الصف",
        "Topic": "الموضوع",
        "Cues": "إشارات",
        "Summary": "الملخص",
        "Owner": "المسؤول",
        "Due": "الموعد",
        "Overdue": "متأخر",
        "Item": "البند",
        "Description": "الوصف",
        "Status": "الحالة",
        "Priority": "الأولوية",
        "Task": "المهمة",
        "Reason": "السبب",
        "Made by": "بواسطة",
        "Today": "اليوم",
        "Workstream": "مسار العمل",
        "Action": "الإجراء",
        "No.": "رقم",
        "Decision": "القرار",
        "ID": "المعرّف",
        "Issue": "المشكلة",
        "Raised": "تاريخ الطرح",
        "Responsible": "المنفّذ",
        "Accountable": "المساءل",
        "Consulted": "المستشار",
        "Informed": "المُبلَّغ",
        "Objective": "الهدف",
        "Measure": "المقياس",
        "Target": "المستهدف",
        "Initiative": "المبادرة",
        "Quantity": "الكمية",
        "Unit price": "سعر الوحدة",
        "Qty": "الكمية",
        "Price": "السعر",
        "Amount": "المبلغ",
        "Subtotal": "المجموع الفرعي",
        "Category": "الفئة",
        "Criterion": "المعيار",
        "Weight": "الوزن",
        "Rank": "الترتيب",
        "Response": "الاستجابة",
        "Likelihood": "الاحتمال",
        "Impact": "الأثر",
        "message": "رسالة",
        "The first {n} letters left over, read row by row, spell": "أول {n} حرفًا متبقيًا، تُقرأ صفًا بعد صف، تكوّن",
    }
}
MONTHS = {
    "ar": ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
}
DAYS = {
    "ar": ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
}
DAYS_SHORT = {
    "ar": ["ن", "ث", "ر", "خ", "ج", "س", "ح"],
}


class Writing(NamedTuple):
    script: str
    lang: str
    rtl: bool
    digits: str

    @property
    def alphabet(self):
        return ALPHABETS[self.script]

    @property
    def ordinals(self):
        return list(ORDINALS[self.script])

    @property
    def dir(self):
        return ' dir="rtl"' if self.rtl else ""


def script_of(text):
    counts = {}
    latin = 0
    for ch in str(text or ""):
        code = ord(ch)
        if ch.isascii():
            latin += ch.isalpha()
            continue
        for name, spans in RANGES.items():
            if any(low <= code <= high for low, high in spans):
                counts[name] = counts.get(name, 0) + 1
                break
        else:
            if ch.isalpha() and unicodedata.name(ch, "").startswith("LATIN"):
                latin += 1
    if not counts and not latin:
        return None
    best = max(counts, key=counts.get) if counts else None
    return best if best and counts[best] >= latin else "latin"


def body_text(doc):
    text = getattr(doc, "source_text", None)
    if text is None:
        try:
            text = doc.path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError, AttributeError):
            text = ""
    head, mark, rest = text.partition("\n---")
    if mark and all(not row.strip() or SETTING.match(row) for row in head.splitlines()):
        text = rest
    return "\n".join(row for row in text.splitlines() if not row.lstrip().startswith((":::", "%%")) and not SETTING.match(row))


def doc_writing(doc):
    found = getattr(doc, "_writing", None)
    if found:
        return found
    from ..parse import page_lang

    lang = page_lang(getattr(doc, "cfg", {}) or {})
    lang = lang.split("-")[0]
    text = body_text(doc)
    script = LANG_SCRIPT.get(lang)
    if not script:
        script = script_of(text) or "latin"
        if script != "latin" and lang == "en" and not str((getattr(doc, "cfg", {}) or {}).get("language", "")).strip():
            lang = next((code for code, name in LANG_SCRIPT.items() if name == script), lang)
    eastern = len(re.findall(r"[\u0660-\u0669]", text))
    persian = len(re.findall(r"[\u06f0-\u06f9]", text))
    western = len(re.findall(r"[0-9]", text))
    digits = "eastern" if eastern > western and eastern >= persian else "persian" if persian > western else "western"
    found = Writing(script, lang, script in RTL, digits)
    try:
        doc._writing = found
    except AttributeError:
        pass
    return found


def writing(doc, *texts):
    base = doc_writing(doc)
    script = script_of(" ".join(str(text) for text in texts if text))
    if not script or script == base.script:
        return base
    if script == "latin" and base.script != "latin":
        return Writing("latin", "en", False, base.digits)
    return Writing(script, next((code for code, name in LANG_SCRIPT.items() if name == script), base.lang), script in RTL, base.digits)


def digits(value, how):
    text = str(value)
    how = how.digits if isinstance(how, Writing) else how
    if how == "eastern":
        return text.translate(EASTERN)
    if how == "persian":
        return text.translate(PERSIAN)
    return text


def term(how, english):
    return TERMS.get(how.lang, {}).get(english, english) if how.script != "latin" or how.lang in TERMS else english


def plural(how, count, one, many):
    return term(how, one if count == 1 else many)


def month_names(how):
    return MONTHS.get(how.lang)


def day_names(how, short=False):
    return (DAYS_SHORT if short else DAYS).get(how.lang)


def letters_of(word, how=None):
    text = unicodedata.normalize("NFC", str(word or "")).replace(TATWEEL, "")
    text = "".join(ch for ch in text if unicodedata.category(ch) not in {"Mn", "Me"})
    if how is not None and how.script == "arabic":
        text = text.translate(FOLD)
    return "".join(ch for ch in text.upper() if ch.isalpha())
