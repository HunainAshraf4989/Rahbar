"""Bilingual relay practice material. Only prompts and options leave the server before submission."""

QUIZ = [
    {
        "prompt": ["What does a relay let a small control signal do?", "ریلے کی مدد سے چھوٹا کنٹرول سگنل کیا کر سکتا ہے؟"],
        "options": [
            ["Store energy for later use", "توانائی ذخیرہ کرنا"],
            ["Switch a higher-current circuit", "زیادہ کرنٹ والے سرکٹ کو آن یا آف کرنا"],
            ["Measure battery voltage", "بیٹری کا وولٹیج ناپنا"],
            ["Limit the load current", "لوڈ کا کرنٹ محدود کرنا"],
        ],
        "key": 1,
        "why": ["A relay uses a small control signal to switch a separate load circuit.",
                "ریلے چھوٹے کنٹرول سگنل سے لوڈ کے الگ سرکٹ کو آن یا آف کرتا ہے۔"],
    },
    {
        "prompt": ["What forms around the coil when current flows?", "کرنٹ گزرنے پر کوائل کے گرد کیا بنتا ہے؟"],
        "options": [["A permanent magnet", "مستقل مقناطیس"], ["An open contact", "کھلا کانٹیکٹ"],
                    ["A magnetic field", "مقناطیسی میدان"], ["An insulating layer", "موصل کے گرد حفاظتی تہہ"]],
        "key": 2,
        "why": ["Current through the coil creates the magnetic field that moves the armature.",
                "کوائل کا کرنٹ مقناطیسی میدان بناتا ہے جو آرمیچر کو حرکت دیتا ہے۔"],
    },
    {
        "prompt": ["Which part moves when the electromagnet attracts it?", "برقی مقناطیس کس حصے کو اپنی طرف کھینچتا ہے؟"],
        "options": [["The armature", "آرمیچر"], ["The housing", "بیرونی خول"],
                    ["The winding", "وائنڈنگ"], ["The terminal", "ٹرمینل"]],
        "key": 0,
        "why": ["The armature moves the contacts as it is pulled towards the electromagnet.",
                "آرمیچر مقناطیس کی طرف کھنچ کر کانٹیکٹس کی حالت بدلتا ہے۔"],
    },
    {
        "prompt": ["A normally open relay is at rest. What is the state of its load contacts?",
                   "نارملی اوپن ریلے میں کوائل بند ہو تو لوڈ کے کانٹیکٹس کس حالت میں ہوتے ہیں؟"],
        "options": [["Closed", "ملے ہوئے"], ["Switching repeatedly", "بار بار حالت بدلتے ہوئے"],
                    ["Permanently joined", "مستقل جڑے ہوئے"], ["Open", "الگ الگ"]],
        "key": 3,
        "why": ["Normally open describes the gap between the contacts when the coil has no power.",
                "نارملی اوپن کا مطلب ہے کہ کوائل کو بجلی نہ ملنے پر کانٹیکٹس الگ رہتے ہیں۔"],
    },
    {
        "prompt": ["Which relay can retain its switched state after coil power is removed?",
                   "کوائل کی سپلائی بند ہونے کے بعد کون سا ریلے اپنی بدلی ہوئی حالت برقرار رکھ سکتا ہے؟"],
        "options": [["A non-latching relay", "نان لیچنگ ریلے"], ["A latching relay", "لیچنگ ریلے"],
                    ["Both types", "دونوں اقسام"], ["Neither type", "کوئی بھی نہیں"]],
        "key": 1,
        "why": ["A latching relay can keep its state. A non-latching relay returns to rest.",
                "لیچنگ ریلے حالت برقرار رکھ سکتا ہے۔ نان لیچنگ ریلے واپس آ جاتا ہے۔"],
    },
]

VIVA = [
    {
        "prompt": ["Why use a relay between a small switch and a high-current load?",
                   "چھوٹے سوئچ اور زیادہ کرنٹ والے لوڈ کے درمیان ریلے کیوں استعمال کرتے ہیں؟"],
        "segments": ["relay-purpose", "relay-vehicle"],
        "points": [["The small switch controls the coil with a low current.", "چھوٹا سوئچ کم کرنٹ سے کوائل کو کنٹرول کرتا ہے۔"],
                   ["The relay contacts carry the larger load current.", "ریلے کے کانٹیکٹس لوڈ کا زیادہ کرنٹ گزارتے ہیں۔"]],
    },
    {
        "prompt": ["Explain how current in the coil closes normally open contacts.",
                   "کوائل میں کرنٹ گزرنے سے نارملی اوپن کانٹیکٹس کیسے ملتے ہیں؟"],
        "segments": ["relay-coil", "relay-movement", "relay-contacts"],
        "points": [["The energized coil creates a magnetic field.", "کوائل میں کرنٹ سے مقناطیسی میدان بنتا ہے۔"],
                   ["The magnetic pull moves the armature and closes the contacts.", "مقناطیسی کشش آرمیچر کو کھینچتی ہے اور کانٹیکٹس مل جاتے ہیں۔"]],
    },
    {
        "prompt": ["What happens inside a non-latching, normally open relay when coil power is removed?",
                   "نان لیچنگ نارملی اوپن ریلے کی کوائل کی سپلائی بند ہو تو اندر کیا ہوتا ہے؟"],
        "segments": ["relay-return", "relay-coil", "relay-contacts"],
        "points": [["The magnetic field collapses.", "مقناطیسی میدان ختم ہو جاتا ہے۔"],
                   ["The armature returns and the contacts separate.", "آرمیچر واپس آتا ہے اور کانٹیکٹس الگ ہو جاتے ہیں۔"]],
    },
]
