# -*- coding: utf-8 -*-
"""كل الكلام اللي الطالب بيشوفه. غيّر هنا وبس."""

# -- the menu --------------------------------------------------------------
MENU_MEDICAL = "🎙️ تفريغ محاضرة"
MENU_IMAGES = "🖼️ صور على المحاضرة"
MENU_SHARE = "💬 شارك البوت"
MENU_SETTINGS = "⚙️ الإعدادات"
MENU_STATS = "📊 إحصائيات البوت"

MENU = {
    "keyboard": [
        [{"text": MENU_MEDICAL}, {"text": MENU_IMAGES}],
        [{"text": MENU_SHARE}, {"text": MENU_SETTINGS}],
        [{"text": MENU_STATS}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}

# -- first contact ---------------------------------------------------------
WELCOME = (
    "أهلاً 👋\n\n"
    "حوّل أي ريكورد محاضرة لمذكرة PDF منظمة بدون استهلاك من باقة تليجرام، وبدون تحميل للريكورد!\n\n"
    "اعمل Forward للريكورد من أي قناة أو جروب في ثواني.\n\n"
    "اختار اللي محتاجه من تحت:\n\n"
    "🎙️ تفريغ محاضرة: ابعت الريكورد وخد مذكرة PDF منظمة.\n"
    "🖼️ صور على المحاضرة: صور توضيحية للمحاضرة في ملف PDF.\n"
    "💬 شارك البوت: ابعت رابطك لأصحابك.\n"
    "⚙️ الإعدادات: الصور جوه المذكرة واللغة.\n\n"
    "الحد اليومي {n} تسجيلات، والتسجيل لحد {minutes} دقيقة.\n"
    "التسجيل بيروح لخدمة تفريغ بتحوّله نص، وأول ما المذكرة تخلص بنمسحه من عندنا.\n"
    "اتأكد إن مسموح لك تشارك التسجيل ده."
)

HELP = (
    "❓ المساعدة\n\n"
    "إزاي أفرّغ محاضرة؟\n"
    "ابعت الريكورد (أو Forward) واختار من الزراير اللي تحتيه.\n\n"
    "بياخد قد إيه؟\n"
    "خلال دقايق حسب طول المحاضرة، ورسالة التقدم بتوريك وصلت لفين.\n\n"
    "إيه الحدود؟\n"
    "الملف لحد {mb} MB، والتسجيل لحد {minutes} دقيقة، وطلب واحد في نفس الوقت.\n\n"
    "عايز أوقف طلب؟\n"
    "ابعت /cancel.\n\n"
    "الأوامر:\n"
    "/start القائمة الرئيسية\n"
    "/lang اللغة\n"
    "/cancel إيقاف الطلب"
)

# -- the three things he can ask for --------------------------------------
ASK_MODE = "🎧 وصل الريكورد. تحب تطلع منه إيه؟"
SEND_RECORDING = ("🎙️ ابعت ريكورد المحاضرة (أو اعمل Forward له) "
                  "وأنا أسألك تحب تطلع منه إيه.")
MODE_MEDICAL = "📝 تفريغ طبي"
MODE_QUESTIONS = "❓ الأسئلة المهمة"
MODE_VERBATIM = "📜 تفريغ حرفي"
MODE_NAMES = {"medical": MODE_MEDICAL, "questions": MODE_QUESTIONS, "verbatim": MODE_VERBATIM}

MODE_KEYBOARD = {"inline_keyboard": [[
    {"text": MODE_MEDICAL, "callback_data": "mode:medical"},
    {"text": MODE_QUESTIONS, "callback_data": "mode:questions"},
], [
    {"text": MODE_VERBATIM, "callback_data": "mode:verbatim"},
]]}

# -- slides ----------------------------------------------------------------
SLIDES_OK = ("تمام ✅ هستخدم صور السلايدات دي في المذكرة.\n"
             "ابعتلي تسجيل المحاضرة دلوقتي.")
SLIDES_BAD = "مش عارف أقرا الملف ده. ابعته PDF أو PowerPoint (pptx)."
SLIDES_NO_FIGURES = "استلمت السلايدات، بس مفيهاش صور واضحة أحطها. المذكرة هتطلع من غير صور."
SLIDES_OFF = ("وصلت السلايدات، بس الصور مقفولة في الإعدادات.\n"
              "افتحها من ⚙️ الإعدادات لو عايز الصور في المذكرة.")
IMAGES_NAME = ("🖼️ صور على محاضرة\n\n"
               "اكتب اسم المحاضرة (زي: The ovary، Adrenal gland)، وأنا أدور في كتب المادة "
               "وفي ملفاتك وأجيب صورها وجداولها في PDF.")
IMAGES_WORKING = "🔎 بدور على صور «{name}»..."
IMAGES_NONE = ("مفيش صور لقيتها لـ «{name}».\n"
               "جرّب اسم تاني زي ما هو مكتوب في الكتاب (مثلاً: The ovary).")
IMAGES_NO_LIBRARY = ("مكتبة الكتب مش موصولة بالبوت دلوقتي، فمش أقدر أجيب صور من الكتاب.\n"
                     "لو بعت سلايدات المحاضرة (PDF أو PowerPoint) مع الريكورد، الصور هتتاخد منها.")
IMAGES_ASK = ("🖼️ صور على المحاضرة\n\n"
              "ابعت سلايدات المحاضرة (PDF أو PowerPoint) الأول، وبعدها ابعت الريكورد، "
              "وأنا أحط صور السلايدات نفسها جوه المذكرة.\n\n"
              "الصور دلوقتي: {state}")

# -- settings --------------------------------------------------------------
SETTINGS_TITLE = "⚙️ الإعدادات"
SETTINGS_LANG = "لغة المذكرة: {lang}"
SETTINGS_IMAGES = "الصور جوه المذكرة: {state}"
LANG_NAMES = {"ar": "عربي", "en": "إنجليزي"}
STATE_ON = "مفعّلة ✅"
STATE_OFF = "مقفولة ⛔"


def settings_text(settings):
    return (SETTINGS_TITLE + "\n\n" + SETTINGS_LANG.format(lang=LANG_NAMES.get(settings["lang"], "عربي"))
            + "\n" + SETTINGS_IMAGES.format(state=STATE_ON if settings["images"] else STATE_OFF))


def settings_keyboard(settings):
    other = "en" if settings["lang"] == "ar" else "ar"
    return {"inline_keyboard": [
        [{"text": "🌐 اللغة: " + LANG_NAMES.get(settings["lang"], "عربي"),
          "callback_data": "set:lang:" + other}],
        [{"text": ("🖼️ الصور: " + STATE_ON) if settings["images"] else ("🖼️ الصور: " + STATE_OFF),
          "callback_data": "set:img:" + ("0" if settings["images"] else "1")}],
    ]}


SET_LANG = "تمام، لغة المذكرة بقت {lang}."
SET_IMAGES = "تمام، الصور بقت {state}."

# -- on receipt ------------------------------------------------------------
ACK = "تم ✅ بستلم التسجيل."
BUSY = "في تسجيل قبله لسه بيتفرّغ، فدورك جاي بعده."
ONE_AT_A_TIME = ("عندك طلب شغال دلوقتي. استنى يخلص، أو ابعت /cancel لو عايز توقفه.")
CANCELLED = "اتلغى ✅ مش هبعت حاجة."
NOTHING_TO_CANCEL = "مفيش طلب شغال دلوقتي."

# -- progress --------------------------------------------------------------
PROGRESS_DOWNLOAD = "⬇️ بنزّل التسجيل..."
STAGES = (
    "شغال على المحاضرة:\n"
    "1️⃣ تجهيز الصوت\n"
    "2️⃣ تنقية وتحسين الصوت\n"
    "3️⃣ التفريغ والتحليل\n"
    "4️⃣ تنظيم المحتوى\n"
    "5️⃣ تجهيز الملف\n\n"
    "المحاضرات الطويلة بتاخد وقت، هيوصلك الملف أول ما يخلص."
)
PROGRESS_CLEAN = "🧹 بننقّي الصوت ونظبط مستواه..."
PROGRESS_START = "⏳ بفرّغ المحاضرة... ({minutes} دقيقة)."
PROGRESS_PART = "⏳ بفرّغ الجزء {part} من {total}..."
PROGRESS_NOTE = "📝 بجمع المذكرة..."
PROGRESS_QUESTIONS = "❓ بجمع الأسئلة..."
PROGRESS_RENDER = "🖨️ برسم الـ PDF..."
PROGRESS_SEND = "📤 ببعتهولك..."

# -- done ------------------------------------------------------------------
DONE = (
    "✅ المذكرة جاهزة!\n\n"
    "⏱️ مدة التسجيل: {duration}\n"
    "📝 الكلمات: {words}\n"
    "🖼️ الصور: {images}\n\n"
    "📄 في المذكرة:\n"
    "{what}"
)
DONE_CAPTION = "📝 {title} — {pages} صفحة"
WHAT_MEDICAL = ("• ترتيب واضح (فصل ← موضوع ← موضوع فرعي).\n"
                "• جداول للمقارنات والتصنيفات.\n"
                "• صناديق IMPORTANT و MCQ POINT جنب المعلومة.")
WHAT_QUESTIONS = ("• الأسئلة اللي الدكتور شدد عليها، سؤال وجواب.\n"
                  "• كل إجابة من كلامه هو.")
WHAT_VERBATIM = ("• التفريغ الحرفي بكلام الدكتور زي ما اتقال.\n"
                 "• وقت مع كل جزء.")

# -- refusals and failures -------------------------------------------------
DAILY_CAP = ("وصلت للحد اليومي ({n} تسجيلات في اليوم).\n"
             "جرّب تاني بكرة، ولو محتاج أكتر كلمنا.")
DAILY_MINUTES_CAP = "وصلت لحد الدقايق اليومي ({n} دقيقة). جرّب تاني بكرة."
TOO_LONG = ("التسجيل أطول من {minutes} دقيقة. قسّمه جزئين وابعتهم ورا بعض.")
TOO_BIG = ("الملف أكبر من {mb} ميجا. ضغط التسجيل أو ابعته ريكورد، "
           "أو ارفعه على درايف وابعتلي اللينك.")
UNSUPPORTED = "مش عارف أقرا الملف ده. ابعته ريكورد أو صوت (m4a / mp3 / ogg / wav) أو فيديو mp4."
EMPTY = "التسجيل مفيهوش كلام واضح أفرّغه. اتأكد إن الصوت مسموع وجرب تاني."
FAILED = ("معلش، مقدرتش أخلّص المحاضرة دي. غالباً الصوت واطي أو حصلت مشكلة في الخدمة.\n"
          "جرّب تبعتها تاني، ولو نفس المشكلة ابعتلي أول دقيقة منها بس.")
BUSY_SERVICE = "الخدمة مضغوطة شوية دلوقتي. جرّب تبعتها تاني بعد شوية."

# -- share and stats -------------------------------------------------------
SHARE = ("💬 شارك البوت\n\n"
         "ابعت الرابط ده لأصحابك في الدفعة:\n{link}\n\n"
         "أي حد يفتحه ويبدأ يبعت ريكورداته على طول، من غير تسجيل ولا موافقة.")
SHARE_NO_USERNAME = ("💬 شارك البوت\n\n"
                     "مش عارف أجيب رابط البوت دلوقتي. جرّب تاني بعد شوية.")
STATS = ("📊 إحصائيات البوت\n\n"
         "• محاضرات النهاردة على البوت: {today}\n"
         "• محاضراتك النهاردة: {mine}\n"
         "• فاضل لك النهاردة: {left} تسجيل\n"
         "• الحد اليومي: {limit} تسجيل")


def for_error(kind, **kw):
    return {
        "too_long": TOO_LONG,
        "too_big": TOO_BIG,
        "unsupported": UNSUPPORTED,
        "empty": EMPTY,
        "failed": FAILED,
        "busy": BUSY_SERVICE,
    }.get(kind, FAILED)

# the line under the title of a verbatim transcript
META_VERBATIM = "تفريغ حرفي"
META_DURATION = "المدة"
META_WORDS = "كلمة"

# the strip over the questions, and the label on the doctor's own words
STRIP_QUESTIONS = "Important Exam Questions"
STRIP_QUESTIONS_AR = "أهم أسئلة الامتحان"
LABEL_ANSWER = "Answer"
LABEL_ANSWER_AR = "الإجابة"
SAID_DOCTOR = "كلام الدكتور:"
