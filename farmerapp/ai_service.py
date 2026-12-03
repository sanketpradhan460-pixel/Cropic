import logging
import re

from django.conf import settings
import requests

from farmerapp.models import Disease

logger = logging.getLogger(__name__)

LANG_NAMES = {
    "en": "English",
    "bn": "Bengali",
    "hi": "Hindi",
    "mr": "Marathi",
    "kn": "Kannada",
}

GREETINGS = {
    "en": "Namaste! I am your CropSathi AI mentor. Tell me your crop and what you see on the plant.",
    "bn": "নমস্কার! আমি আপনার ক্রপসাথী এআই পরামর্শদাতা। আপনার ফসল এবং গাছে কী দেখছেন তা বলুন।",
    "hi": "नमस्ते! मैं आपका क्रॉपसाथी एआई सलाहकार हूँ। अपनी फसल और पौधे पर जो दिख रहा है वह बताएं।",
    "mr": "नमस्कार! मी तुमचा क्रॉपसाथी एआय सल्लागार आहे. तुमचे पीक आणि झाडावर काय दिसते ते सांगा.",
    "kn": "ನಮಸ್ಕಾರ! ನಾನು ನಿಮ್ಮ ಕ್ರಾಪ್‌ಸಾಥಿ ಎಐ ಸಲಹೆಗಾರ. ನಿಮ್ಮ ಬೆಳೆ ಮತ್ತು ಗಿಡದ ಮೇಲೆ ಏನು ಕಾಣುತ್ತಿದೆ ಎಂದು ಹೇಳಿ.",
}

SCHEME_REPLIES = {
    "en": "Check the Schemes section: PM-KISAN provides ₹6,000/year income support, and PMFBY covers crop loss (report within 72 hours on 14447). Kisan Call Centre is 1800-180-1551.",
    "bn": "প্রকল্প বিভাগ দেখুন: পিএম-কিষান বছরে ₹6,000 সহায়তা দেয়, এবং পিএমএফবিওয়াই ফসলের ক্ষতি পূরণ করে (৭২ ঘণ্টার মধ্যে ১৪৪৪৭ নম্বরে জানান)। কিষান কল সেন্টার: 1800-180-1551।",
    "hi": "योजना अनुभाग देखें: पीएम-किसान सालाना ₹6,000 सहायता देता है, और पीएमएफबीवाई फसल नुकसान की भरपाई करता है (72 घंटे के भीतर 14447 पर बताएं)। किसान कॉल सेंटर: 1800-180-1551।",
    "mr": "योजना विभाग पहा: पीएम-किसान वर्षाला ₹6,000 मदत देते आणि पीएमएफबीवाय पीक नुकसानीची भरपाई देते (72 तासांत 14447 वर कळवा). किसान कॉल सेंटर: 1800-180-1551.",
    "kn": "ಯೋಜನೆಗಳ ವಿಭಾಗ ನೋಡಿ: ಪಿಎಂ-ಕಿಸಾನ್ ವರ್ಷಕ್ಕೆ ₹6,000 ನೆರವು ನೀಡುತ್ತದೆ, ಪಿಎಂಎಫ್‌ಬಿವೈ ಬೆಳೆ ನಷ್ಟಕ್ಕೆ ಪರಿಹಾರ ನೀಡುತ್ತದೆ (72 ಗಂಟೆಗಳೊಳಗೆ 14447ಗೆ ತಿಳಿಸಿ). ಕಿಸಾನ್ ಕಾಲ್ ಸೆಂಟರ್: 1800-180-1551.",
}

MARKET_REPLIES = {
    "en": "Open the Prices & Market section to compare farmer listings and check official mandi rates on Agmarknet (agmarknet.gov.in) and e-NAM (enam.gov.in) before selling.",
    "bn": "বিক্রির আগে বাজারদর বিভাগে কৃষকদের দাম তুলনা করুন এবং এগমার্কনেট (agmarknet.gov.in) ও ই-ন্যাম (enam.gov.in)-এ সরকারি মান্ডি দর দেখুন।",
    "hi": "बेचने से पहले भाव और बाजार अनुभाग में किसानों के भाव तुलना करें और एगमार्कनेट (agmarknet.gov.in) व ई-नाम (enam.gov.in) पर आधिकारिक मंडी भाव देखें।",
    "mr": "विकण्यापूर्वी बाजार विभागात शेतकऱ्यांचे भाव तपासा आणि अ‍ॅगमार्कनेट (agmarknet.gov.in) व ई-नाम (enam.gov.in) वर अधिकृत मंडी भाव पहा.",
    "kn": "ಮಾರಾಟ ಮಾಡುವ ಮೊದಲು ಮಾರುಕಟ್ಟೆ ವಿಭಾಗದಲ್ಲಿ ಬೆಲೆಗಳನ್ನು ಹೋಲಿಸಿ ಮತ್ತು ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್ (agmarknet.gov.in) ಹಾಗೂ ಇ-ನ್ಯಾಮ್ (enam.gov.in) ನಲ್ಲಿ ಅಧಿಕೃತ ಮಂಡಿ ದರ ನೋಡಿ.",
}

FERT_REPLIES = {
    "en": "Get a Soil Health Card test first. Use compost or vermicompost for part of nutrient needs, and apply urea/DAP strictly per tested soil dosage.",
    "bn": "প্রথমে মৃত্তিকা স্বাস্থ্য কার্ড পরীক্ষা করান। পুষ্টির অংশ হিসেবে কম্পোস্ট বা কেঁচো সার দিন এবং পরীক্ষার পরামর্শ অনুযায়ী ইউরিয়া/ডিএপি ব্যবহার করুন।",
    "hi": "पहले मृदा स्वास्थ्य कार्ड जांच कराएं। पोषण के लिए कंपोस्ट या वर्मीकंपोस्ट का उपयोग करें और मिट्टी परीक्षण की मात्रा के अनुसार ही यूरिया/डीएपी डालें।",
    "mr": "आधी मृदा आरोग्य पत्रिका तपासणी करून घ्या. कंपोस्ट किंवा गांडूळ खत वापरा आणि तपासलेल्या प्रमाणानुसारच युरिया/डीएपी द्या.",
    "kn": "ಮೊದಲು ಮಣ್ಣಿನ ಆರೋಗ್ಯ ಕಾರ್ಡ್ ಪರೀಕ್ಷೆ ಮಾಡಿಸಿ. ಕಂಪೋಸ್ಟ್ ಅಥವಾ ಎರೆಹುಳು ಗೊಬ್ಬರ ಬಳಸಿ ಮತ್ತು ಪರೀಕ್ಷಿತ ಪ್ರಮಾಣದಂತೆ ಯೂರಿಯಾ/ಡಿಎಪಿ ನೀಡಿ.",
}


PEST_REPLIES = {
    "en": "Check leaf undersides for caterpillars, aphids, thrips, or whiteflies. Remove heavily damaged leaves, install yellow sticky traps, try neem-based spray in the evening, and consult your nearest KVK before using chemical insecticides.",
    "bn": "পাতার নিচে শুঁয়োপোকা, জাবপোকা, থ্রিপস বা সাদা মাছি আছে কিনা দেখুন। বেশি ক্ষতিগ্রস্ত পাতা সরিয়ে ফেলুন, হলুদ আঠালো ফাঁদ বসান, সন্ধ্যায় নিম-ভিত্তিক স্প্রে ব্যবহার করতে পারেন এবং রাসায়নিক কীটনাশক দেওয়ার আগে নিকটস্থ কেভিকে-র পরামর্শ নিন।",
    "hi": "पत्ती की निचली सतह पर सुंडी, माहू (चेपा), थ्रिप्स या सफेद मक्खी की जांच करें। अधिक प्रभावित पत्तियां हटा दें, पीले चिपचिपे ट्रैप लगाएं, शाम को नीम आधारित छिड़काव करें और रासायनिक कीटनाशक से पहले अपने नजदीकी केवीके (KVK) से सलाह लें।",
    "mr": "पानांच्या खालच्या बाजूला अळी, मावा, फुलकिडे किंवा पांढरी माशी आहे का ते तपासा. जास्त खराब झालेली पाने काढून टाका, पिवळे चिकट सापळे लावा, संध्याकाळी निंबोळी अर्क फवारा आणि रासायनिक कीटकनाशकापूर्वी जवळच्या केव्हीकेचा सल्ला घ्या.",
    "kn": "ಎಲೆಯ ಕೆಳಭಾಗದಲ್ಲಿ ಹುಳು, ಹೇನು, ಥ್ರಿಪ್ಸ್ ಅಥವಾ ಬಿಳಿ ನೊಣ ಇದೆಯೇ ನೋಡಿ. ಹೆಚ್ಚು ಹಾನಿಯಾದ ಎಲೆಗಳನ್ನು ತೆಗೆದುಹಾಕಿ, ಹಳದಿ ಅಂಟು ಬಲೆಗಳನ್ನು ಇಡಿ, ಸಂಜೆ ಬೇವಿನ ಆಧಾರಿತ ಸಿಂಪಡಣೆ ಬಳಸಿ ಮತ್ತು ರಾಸಾಯನಿಕ ಕೀಟನಾಶಕಕ್ಕೆ ಮೊದಲು ಸಮೀಪದ ಕೆವಿಕೆ ಸಲಹೆ ಪಡೆಯಿರಿ.",
}

WILT_REPLIES = {
    "en": "Wilting can be caused by water stress, waterlogging, root rot, or stem borers. Check soil moisture and root colour; drain standing water if waterlogged, avoid over-watering, and consult your nearest KVK with a plant sample.",
    "bn": "গাছ ঝিমিয়ে পড়ার কারণ হতে পারে জলের অভাব, জলাবদ্ধতা, শিকড় পচা বা ডাঁটা ছিদ্রকারী পোকা। মাটির আর্দ্রতা ও শিকড়ের রঙ পরীক্ষা করুন; জল জমে থাকলে নিকাশ করুন এবং গাছের নমুনা নিয়ে নিকটস্থ কেভিকে-তে দেখান।",
    "hi": "पौधे के मुरझाने का कारण पानी की कमी, जलभराव, जड़ सड़न या तना छेदक कीट हो सकता है। मिट्टी की नमी और जड़ का रंग जांचें; पानी भरा हो तो निकासी करें और पौधे के नमूने के साथ नजदीकी केवीके से संपर्क करें।",
    "mr": "झाड कोमेजण्याचे कारण पाण्याचा ताण, पाणी साचणे, मुळकुज किंवा खोडकिडा असू शकते. जमिनीतील ओलावा व मुळांचा रंग तपासा; पाणी साचले असल्यास निचरा करा आणि नमुना घेऊन जवळच्या केव्हीकेत दाखवा.",
    "kn": "ಗಿಡ ಬಾಡಲು ನೀರಿನ ಕೊರತೆ, ನೀರು ನಿಲ್ಲುವುದು, ಬೇರು ಕೊಳೆತ ಅಥವಾ ಕಾಂಡ ಕೊರಕ ಕಾರಣವಾಗಬಹುದು. ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ಬೇರಿನ ಬಣ್ಣ ಪರಿಶೀಲಿಸಿ; ನೀರು ನಿಂತಿದ್ದರೆ ಹೊರಹಾಕಿ ಮತ್ತು ಸಮೀಪದ ಕೆವಿಕೆಗೆ ಸಸಿ ಮಾದರಿ ತೋರಿಸಿ.",
}

DEFAULT_REPLIES = {
    "en": "Tell me your crop (e.g., rice, potato, tomato) and visible symptoms (spots, yellowing, curling, insects, or wilting), or upload a clear leaf photo in Diagnose. For urgent advice, call Kisan Call Centre: 1800-180-1551.",
    "bn": "আপনার ফসল (যেমন ধান, আলু, টমেটো) এবং গাছে কী লক্ষণ দেখা যাচ্ছে (দাগ, হলুদ হওয়া, পাতা কোঁকড়ানো, পোকা বা ঝিমিয়ে পড়া) তা বলুন, অথবা 'রোগ পরীক্ষা' বিভাগে পাতার পরিষ্কার ছবি আপলোড করুন। জরুরি পরামর্শের জন্য কিষান কল সেন্টার: 1800-180-1551।",
    "hi": "अपनी फसल (जैसे धान, आलू, टमाटर) और दिखने वाले लक्षण (धब्बे, पीलापन, पत्तियों का मुड़ना, कीट या मुरझाना) बताएं, या 'पत्ती जांच' में साफ फोटो अपलोड करें। त्वरित सहायता के लिए किसान कॉल सेंटर: 1800-180-1551।",
    "mr": "तुमचे पीक (उदा. भात, बटाटा, टोमॅटो) आणि दिसणारी लक्षणे (डाग, पिवळेपणा, पाने मुरगळणे, कीड किंवा कोमेजणे) सांगा, किंवा 'तपासणी' मध्ये पानाचा स्पष्ट फोटो अपलोड करा. तात्काळ मदतीसाठी किसान कॉल सेंटर: 1800-180-1551.",
    "kn": "ನಿಮ್ಮ ಬೆಳೆ (ಉದಾ. ಭತ್ತ, ಆಲೂಗಡ್ಡೆ, ಟೊಮೆಟೊ) ಮತ್ತು ಕಾಣುವ ಲಕ್ಷಣಗಳನ್ನು (ಚುಕ್ಕೆಗಳು, ಹಳದಿ ಬಣ್ಣ, ಎಲೆ ಸುರುಳಿ, ಕೀಟ ಅಥವಾ ಬಾಡುವಿಕೆ) ತಿಳಿಸಿ, ಅಥವಾ 'ರೋಗ ಪತ್ತೆ'ಯಲ್ಲಿ ಸ್ಪಷ್ಟ ಎಲೆಯ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ. ತುರ್ತು ಸಲಹೆಗೆ ಕಿಸಾನ್ ಕಾಲ್ ಸೆಂಟರ್: 1800-180-1551.",
}

FIELD_LABELS = {
    "en": ("Symptoms", "Guidance", "Prevention", "Upload a clear leaf photo in Diagnose or consult your nearest KVK before spraying."),
    "bn": ("লক্ষণ", "পরামর্শ", "প্রতিরোধ", "স্প্রে করার আগে 'রোগ পরীক্ষা' বিভাগে পাতার পরিষ্কার ছবি আপলোড করুন বা নিকটস্থ কেভিকে-র পরামর্শ নিন।"),
    "hi": ("लक्षण", "सलाह", "रोकथाम", "छिड़काव से पहले 'पत्ती जांच' में साफ फोटो अपलोड करें या अपने नजदीकी केवीके से सलाह लें।"),
    "mr": ("लक्षणे", "मार्गदर्शन", "प्रतिबंध", "फवारणीपूर्वी 'पानाची तपासणी' मध्ये स्पष्ट फोटो अपलोड करा किंवा जवळच्या केव्हीकेचा सल्ला घ्या."),
    "kn": ("ಲಕ್ಷಣಗಳು", "ಮಾರ್ಗದರ್ಶನ", "ತಡೆಗಟ್ಟುವಿಕೆ", "ಸಿಂಪಡಿಸುವ ಮೊದಲು 'ರೋಗ ಪತ್ತೆ'ಯಲ್ಲಿ ಸ್ಪಷ್ಟ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ ಅಥವಾ ಸಮೀಪದ ಕೆವಿಕೆ ಸಲಹೆ ಪಡೆಯಿರಿ."),
}

_GREETING_RE = re.compile(
    r"(?:^|\b)(hi|hello|hey|namaste|namaskar|hii+)(?:\b|$)"
    r"|নমস্কার|হ্যালো|नमस्ते|नमस्कार|ನಮಸ್ಕಾರ",
    re.IGNORECASE,
)


def _clean_ai_text(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\[\d+\]", "", text)
    return text.strip()


def _match_published_disease(query: str) -> Disease | None:
    q = query.lower()
    published = Disease.objects.select_related("crop").filter(
        publication_status=Disease.STATUS_PUBLISHED,
        crop__is_active=True,
    )
    for disease in published:
        if disease.name.lower() in q or (disease.code and disease.code.lower() in q):
            return disease
    keywords = {
        "brown spot": "brownspot",
        "বাদামি দাগ": "brownspot",
        "भूरा धब्बा": "brownspot",
        "blast": "blast",
        "ব্লাস্ট": "blast",
        "झुलसा": "blast",
        "bacterial": "blb",
        "early blight": "early",
        "late blight": "late",
        "scab": "apple_scab",
        "mildew": "powdery_mildew",
        "rust": "corn_rust",
        "curl": "leafcurl",
        "कোঁকড়ানো": "leafcurl",
        "मुड़": "leafcurl",
        "मुरगळ": "leafcurl",
        "yellow": "leafcurl",
        "হলুদ": "leafcurl",
        "पील": "leafcurl",
        "पिवळ": "leafcurl",
        "ಹಳದಿ": "leafcurl",
        "spots": "brownspot",
        "spot": "brownspot",
        "দাগ": "brownspot",
        "धब्ब": "brownspot",
        "डाग": "brownspot",
        "ಚುಕ್ಕೆ": "brownspot",
    }
    for kw, code in keywords.items():
        if kw in q:
            hit = published.filter(code__iexact=code).first()
            if hit:
                return hit
    return None


def ask_crop_mentor(user_message: str, language: str = "en") -> dict[str, str]:
    """Return advice from Perplexity API if configured, else grounded DB + CropSathi guidance."""
    lang = language if language in LANG_NAMES else "en"
    api_key = getattr(settings, "PERPLEXITY_API_KEY", "").strip()

    if api_key:
        try:
            response = requests.post(
                "https://api.perplexity.ai/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "sonar",
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                f"You are CropSathi AI, an agricultural assistant for farmers. "
                                f"Reply concisely and practically in {LANG_NAMES[lang]}. "
                                "Never invent chemical pesticide dosages; advise consulting a local KVK or agriculture officer before spraying."
                            ),
                        },
                        {"role": "user", "content": user_message},
                    ],
                },
                timeout=12,
            )
            if response.status_code == 200:
                content = response.json()["choices"][0]["message"]["content"]
                return {
                    "reply": _clean_ai_text(content),
                    "source": "perplexity_ai",
                }
            logger.warning("Perplexity API returned status %s", response.status_code)
        except Exception as exc:
            logger.warning("Perplexity API unavailable: %s", exc)

    # Structured local/DB knowledge fallback (never fabricates live API responses)
    q = user_message.lower().strip()
    if any(w in q for w in ("scheme", "pm-kisan", "pm kisan", "pmfby", "loan", "insurance", "subsidy", "প্রকল্প", "যোজনা", "प्रकल्प", "योजना", "ಯೋಜನೆ")):
        return {"reply": SCHEME_REPLIES[lang], "source": "knowledge_base"}
    if any(w in q for w in ("price", "mandi", "sell", "market", "agmarknet", "enam", "দাম", "বাজার", "भाव", "मंडी", "बाजार", "ಬೆಲೆ", "ಮಾರುಕಟ್ಟೆ")):
        return {"reply": MARKET_REPLIES[lang], "source": "knowledge_base"}
    if any(w in q for w in ("fertil", "urea", "dap", "compost", "bio", "npk", "সার", "खाद", "खत", "ಗೊಬ್ಬರ")):
        return {"reply": FERT_REPLIES[lang], "source": "knowledge_base"}
    if any(w in q for w in ("insect", "pest", "worm", "caterpillar", "aphid", "whitefly", "bug", "eating", "পোকা", "कीट", "कीड", "अळी", "ಕೀಟ", "ಹುಳು")):
        return {"reply": PEST_REPLIES[lang], "source": "knowledge_base"}
    if any(w in q for w in ("wilt", "wilting", "droop", "dry", "ঝিমি", "শুক", "मुरझा", "सूख", "कोमेज", "ಬಾಡು")):
        return {"reply": WILT_REPLIES[lang], "source": "knowledge_base"}

    matched = _match_published_disease(user_message)
    if matched:
        sym_lbl, guid_lbl, prev_lbl, footer_note = FIELD_LABELS[lang]
        parts = [
            f"{matched.crop.name}: {matched.name}",
            f"{sym_lbl}: {matched.symptoms}",
            f"{guid_lbl}: {matched.treatment_guidance}",
        ]
        if matched.prevention:
            parts.append(f"{prev_lbl}: {matched.prevention}")
        parts.append(footer_note)
        return {"reply": "\n\n".join(parts), "source": "knowledge_base"}

    if _GREETING_RE.search(q):
        return {"reply": GREETINGS[lang], "source": "knowledge_base"}

    return {
        "reply": DEFAULT_REPLIES[lang],
        "source": "knowledge_base",
    }
