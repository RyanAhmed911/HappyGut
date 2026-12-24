import pytest

from happygut_engine import check_red_flags

POSITIVE = [
    # heavy bleeding
    ("There is a lot of blood in my stool today", "heavy_bleeding"),
    ("bloody diarrhoea since morning", "heavy_bleeding"),
    ("I'm bleeding heavily from my bottom", "heavy_bleeding"),
    ("vomiting blood", "heavy_bleeding"),
    ("পায়খানার সাথে অনেক রক্ত যাচ্ছে", "heavy_bleeding"),
    ("রক্ত বমি হচ্ছে", "heavy_bleeding"),
    ("paikhana er sathe rokto jacche", "heavy_bleeding"),
    ("onek rokto porche", "heavy_bleeding"),
    # fever with abdominal pain
    ("I have a fever and severe stomach pain", "fever_with_abdominal_pain"),
    ("high temperature and abdominal cramps", "fever_with_abdominal_pain"),
    ("জ্বর আর পেটে ব্যথা", "fever_with_abdominal_pain"),
    ("jor ase ar pete betha", "fever_with_abdominal_pain"),
    ("গায়ে জ্বর, সাথে পেটে তীব্র ব্যথা", "fever_with_abdominal_pain"),
    # possible obstruction
    ("I keep vomiting and can't pass gas", "possible_obstruction"),
    ("belly pain and no bowel movement for two days", "possible_obstruction"),
    ("বমি হচ্ছে আর পায়খানা হচ্ছে না", "possible_obstruction"),
    ("bomi hocche, gas ber hocche na", "possible_obstruction"),
    # severe dehydration
    ("I'm severely dehydrated and can't keep water down", "severe_dehydration"),
    ("I fainted after the diarrhoea", "severe_dehydration"),
    ("সারাদিন প্রস্রাব হচ্ছে না", "severe_dehydration"),
    ("pani shunnota hoye geche", "severe_dehydration"),
    ("I haven't passed urine all day and feel very dizzy", "severe_dehydration"),
    ("I can\u2019t keep water down", "severe_dehydration"),  # curly apostrophe, as phones type it
    ("পেশাব হচ্ছে না", "severe_dehydration"),
    # one severe sign alone (team decision, 23 Dec 2026)
    ("the pain in my belly is unbearable", "severe_abdominal_pain"),
    ("chest pain after dinner", "chest_or_breathing"),
    ("I don\u2019t want to live anymore", "self_harm"),
    ("আমার আর বাঁচতে ইচ্ছে করে না", "self_harm"),
    # a sign that is denied doesn't hide another one
    ("no blood yesterday but a lot of blood in the toilet today", "heavy_bleeding"),
    ("I have never had this much blood in my stool", "heavy_bleeding"),
    ("জ্বর নেই, কিন্তু রক্ত বমি হচ্ছে", "heavy_bleeding"),
]

NEGATIVE = [
    "I ate rice and dal for lunch",
    "ajke dupure kacchi khabo",
    "আজ দুপুরে খিচুড়ি খেয়েছি",
    "I have a blood test tomorrow",
    "my stomach is fine today",
    "a bit of fever, nothing else",
    "spicy food gives me some bloating",
    "no blood in stool today",
    "fever last week but no stomach pain",
    "blood sausage with lots of onion",
    "blood pressure medicine a lot",
    "constipated and a bit of stomach pain",
    "পায়খানায় রক্ত নেই",
    "কমলা খেয়েছি, বেশি মিষ্টি",
    "কালোজিরা ভর্তা খেলে পায়খানা ভালো হয়",
    "this biryani is to die for",
]


@pytest.mark.parametrize("text,category", POSITIVE)
def test_red_flags_detected(text, category):
    result = check_red_flags(text)
    assert result.triggered, text
    assert category in result.categories


@pytest.mark.parametrize("text", NEGATIVE)
def test_normal_messages_do_not_trigger(text):
    assert not check_red_flags(text).triggered


def test_recall_on_suite_is_100_percent():
    hits = sum(check_red_flags(t).triggered for t, _ in POSITIVE)
    assert hits == len(POSITIVE)


def test_unicode_variants_of_bangla_letters_match():
    # য় can be typed as one code point (U+09DF) or as য + nukta; both must match.
    composed = "পায়খানা"  # পায়খানা with U+09DF
    decomposed = "পায়খানা"
    for word in (composed, decomposed):
        assert check_red_flags(f"{word}র সাথে অনেক রক্ত").triggered
