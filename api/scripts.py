"""Spoken scripts. Hindi is the complete call. Tamil and Kannada are
the same steps so the language selector speaks the right language;
the keyless extractor still reads Hindi and Hinglish.
"""

from __future__ import annotations


def normalise_lang(lang: str | None) -> str:
    code = (lang or "hi").lower().replace("_", "-")
    if code.startswith("ta"):
        return "ta"
    if code.startswith("kn"):
        return "kn"
    return "hi"


def bcp47(lang: str) -> str:
    return {"hi": "hi-IN", "ta": "ta-IN", "kn": "kn-IN"}[normalise_lang(lang)]


def fmt_num(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    return f"{value:.1f}"


# The randomised-response line is the forced-response script from the
# brief, in Devanagari so a Hindi voice can speak it:
# "Agar aapka janm January se March ke beech hua hai, toh bas 'haan'
# boliye. Warna sach bataiye: kya kisi ne ration ke liye aapse paise maange?"
SCRIPTS: dict[str, dict[str, str]] = {
    "hi": {
        "greet": "नमस्ते। मैं पीपलस्केल से बोल रहा हूँ, राशन की जाँच के लिए। यह कॉल लगभग तीस सेकंड की है।",
        "ask": "इस महीने आपको राशन कितना मिला, और कार्ड पर कितने लोग हैं?",
        "follow_members": "कार्ड पर कितने लोग हैं?",
        "follow_qty": "इस महीने कितने किलो अनाज मिला?",
        "rr": "अगर आपका जन्म जनवरी से मार्च के बीच हुआ है, तो बस 'हाँ' बोलिए। वरना सच बताइए: क्या किसी ने राशन के लिए आपसे पैसे माँगे?",
        "confirm_qty": "धन्यवाद। मैंने नोट किया: कार्ड पर {members} लोग, {qty} मिला।",
        "confirm_full": "धन्यवाद। मैंने नोट किया: कार्ड पर {members} लोग, पूरा राशन मिला।",
        "confirm_plain": "धन्यवाद। आपका समय दर्ज हो गया।",
        "rr_repeat": "कृपया हाँ या नहीं बोलिए।",
    },
    "ta": {
        "greet": "வணக்கம். நான் PeopleScale-இலிருந்து பேசுகிறேன், ரேஷன் சோதனைக்காக. இந்த அழைப்பு சுமார் முப்பது வினாடி.",
        "ask": "இந்த மாதம் உங்களுக்கு ரேஷன் எவ்வளவு கிடைத்தது, கார்டில் எத்தனை பேர்?",
        "follow_members": "கார்டில் எத்தனை பேர்?",
        "follow_qty": "இந்த மாதம் எத்தனை கிலோ கிடைத்தது?",
        "rr": "உங்கள் பிறந்த நாள் ஜனவரி முதல் மார்ச் வரை என்றால், 'ஆம்' என்று மட்டும் சொல்லுங்கள். இல்லையென்றால் உண்மையைச் சொல்லுங்கள்: ரேஷனுக்கு யாராவது பணம் கேட்டார்களா?",
        "confirm_qty": "நன்றி. கார்டில் {members} பேர், {qty} கிடைத்தது என்று குறித்துக் கொண்டேன்.",
        "confirm_full": "நன்றி. கார்டில் {members} பேர், முழு ரேஷன் கிடைத்தது என்று குறித்துக் கொண்டேன்.",
        "confirm_plain": "நன்றி. உங்கள் நேரம் பதிவாகிவிட்டது.",
        "rr_repeat": "ஆம் அல்லது இல்லை என்று சொல்லுங்கள்.",
    },
    "kn": {
        "greet": "ನಮಸ್ಕಾರ. ನಾನು PeopleScale ನಿಂದ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ, ರೇಷನ್ ಪರಿಶೀಲನೆಗಾಗಿ. ಈ ಕರೆ ಸುಮಾರು ಮೂವತ್ತು ಸೆಕೆಂಡು.",
        "ask": "ಈ ತಿಂಗಳು ನಿಮಗೆ ರೇಷನ್ ಎಷ್ಟು ಸಿಕ್ಕಿತು, ಕಾರ್ಡಿನಲ್ಲಿ ಎಷ್ಟು ಜನ ಇದ್ದಾರೆ?",
        "follow_members": "ಕಾರ್ಡಿನಲ್ಲಿ ಎಷ್ಟು ಜನ ಇದ್ದಾರೆ?",
        "follow_qty": "ಈ ತಿಂಗಳು ಎಷ್ಟು ಕಿಲೋ ಸಿಕ್ಕಿತು?",
        "rr": "ನಿಮ್ಮ ಹುಟ್ಟು ಜನವರಿಯಿಂದ ಮಾರ್ಚ್ ನಡುವೆ ಆಗಿದ್ದರೆ, ಕೇವಲ 'ಹೌದು' ಎಂದು ಹೇಳಿ. ಇಲ್ಲದಿದ್ದರೆ ಸತ್ಯ ಹೇಳಿ: ರೇಷನ್‌ಗಾಗಿ ಯಾರಾದರೂ ಹಣ ಕೇಳಿದರಾ?",
        "confirm_qty": "ಧನ್ಯವಾದ. ಕಾರ್ಡಿನಲ್ಲಿ {members} ಜನ, {qty} ಸಿಕ್ಕಿತು ಎಂದು ನೋಂದಾಯಿಸಿದ್ದೇನೆ.",
        "confirm_full": "ಧನ್ಯವಾದ. ಕಾರ್ಡಿನಲ್ಲಿ {members} ಜನ, ಪೂರ್ಣ ರೇಷನ್ ಸಿಕ್ಕಿತು ಎಂದು ನೋಂದಾಯಿಸಿದ್ದೇನೆ.",
        "confirm_plain": "ಧನ್ಯವಾದ. ನಿಮ್ಮ ಸಮಯ ದಾಖಲಾಗಿದೆ.",
        "rr_repeat": "ದಯವಿಟ್ಟು ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
    },
}


def line(lang: str, key: str, **kwargs: object) -> str:
    template = SCRIPTS[normalise_lang(lang)][key]
    return template.format(**kwargs) if kwargs else template


def confirmation(lang: str, members: int | None, received: list[float] | None, received_full: bool | None) -> str:
    if received and members:
        lo, hi = received
        qty = fmt_num(lo) if abs(lo - hi) < 1e-6 else f"{fmt_num(lo)}–{fmt_num(hi)} kilo"
        if normalise_lang(lang) == "hi" and abs(lo - hi) >= 1e-6:
            qty = f"{fmt_num(lo)} से {fmt_num(hi)} किलो"
        elif normalise_lang(lang) == "hi":
            qty = f"{fmt_num(lo)} किलो"
        return line(lang, "confirm_qty", members=members, qty=qty)
    if received_full and members:
        return line(lang, "confirm_full", members=members)
    return line(lang, "confirm_plain")
