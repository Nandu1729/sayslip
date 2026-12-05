import pytest

from app import db
from app.extraction import extract_rows


def rows(text):
    return extract_rows(text, db.workers())


def test_two_workers_and_an_advance():
    r = rows("Lakshmi ki 600, advance 100. Ramesh ko saat sau")
    assert [(x["worker_name"], x["wage"], x["advance"]) for x in r] == [
        ("Lakshmi", 600, 100), ("Ramesh", 700, 0)]
    assert not any(x["flag"] for x in r)


def test_mixed_scripts_in_one_sentence():
    r = rows("లక్ష్మికి ఆరు వందలు అడ్వాన్స్ 100 रमेश को साढ़े सात सौ")
    assert [(x["worker_name"], x["wage"], x["advance"]) for x in r] == [
        ("Lakshmi", 600, 100), ("Ramesh", 750, 0)]


def test_keyword_after_the_number():
    r = rows("Ramesh 700, 200 advance, 50 cutting")
    assert (r[0]["wage"], r[0]["advance"], r[0]["deduction"]) == (700, 200, 50)


def test_punctuation_preserves_wage_and_advance():
    [row] = rows("Ramesh saat sau. pachaas advance")
    assert (row["worker_name"], row["wage"], row["advance"], row["flag"]) == ("Ramesh", 700, 50, "")


def test_paid_today():
    r = rows("Imran ko aath sau, 500 diya")
    assert (r[0]["wage"], r[0]["paid_today"]) == (800, 500)


def test_spelling_variants_and_suffixes():
    assert rows("Laxmi 600")[0]["worker_name"] == "Lakshmi"
    assert rows("Lakshmiki 600")[0]["worker_name"] == "Lakshmi"
    assert rows("Saraswathi ku aidu vandalu")[0]["wage"] == 500


def test_unknown_name_is_flagged_not_guessed():
    r = rows("Suresh ko 500")
    assert r[0]["worker_id"] is None and r[0]["flag"]
    assert r[0]["worker_name"] == "Suresh"


def test_new_names_are_extracted_from_mixed_speech_without_a_roster():
    text = "J. P. Sharma 650 after deduction 50, दीपक वर्मा को सात सौ। అనిత రెడ్డికి ఎనిమిది వందలు."
    found = extract_rows(text, [])
    assert [(r["worker_name"], r["wage"], r["deduction"]) for r in found] == [
        ("J. P. Sharma", 650, 50), ("दीपक वर्मा", 700, 0), ("అనిత రెడ్డి", 800, 0),
    ]
    assert all(r["worker_id"] is None and r["flag"] for r in found)


def test_exact_names_take_priority_over_particles_and_similar_names():
    assert extract_rows("జానకి 500", [])[0]["worker_name"] == "జానకి"
    assert rows("Mary Jane 700")[0]["worker_id"] is None
    assert rows("Mary Jane 700")[0]["worker_name"] == "Mary Jane"


def test_mixed_microphone_spellings_keep_demo_names_and_adjustments():
    heard = "lakshmiko six hundred. advance वन्द रूपये लु. रामेश जी को सात सौ रुपये. సరస్వతికి ఎనిమిది వందలు రూపాయలు."
    assert [(r["worker_name"], r["wage"], r["advance"], r["flag"]) for r in rows(heard)] == [
        ("Lakshmi", 600, 100, ""), ("Ramesh", 700, 0, ""), ("Saraswati", 800, 0, ""),
    ]
    [mixed] = rows("రమేష్కో ఏడు వందలు రూపాయలు. deduction fifty.")
    assert (mixed["worker_name"], mixed["wage"], mixed["deduction"]) == ("Ramesh", 700, 50)


@pytest.mark.parametrize(("text", "expected"), [
    ("इमरान को आरु बंदलू advance one hundred.", ("Imran", 600, 100)),
    ("इमरान कु आरु बंदलों advance one hundred.", ("Imran", 600, 100)),
    ("रमेश कुएडु बंदलू advance fifty.", ("Ramesh", 700, 50)),
    ("మెరికో ఐదు బందలు advance fifty.", ("Mary", 500, 50)),
    ("సరస్వతికి ఎనిమిది వందలు advance ఏక్సౌ.", ("Saraswati", 800, 100)),
    ("marry को seven hundred advance रेंडू वंदलू.", ("Mary", 700, 200)),
    ("लक्ष्मिकी आज की मज़दूरी is seven hundred.", ("Lakshmi", 700, 0)),
    ("इमरान को six hundred इच्चानों advance एक सौ.", ("Imran", 600, 100)),
    ("रमेश को एड़ु वंदल याभी advance one hundred.", ("Ramesh", 750, 100)),
])
def test_code_mixed_audio_amounts_written_in_another_script(text, expected):
    [row] = rows(text)
    assert (row["worker_name"], row["wage"], row["advance"]) == expected
    assert not row["flag"]


def test_ambiguous_transcribed_scale_does_not_supply_a_missing_wage():
    [row] = rows("Imran ko बंदलू.")
    assert row["wage"] == 0 and row["flag"]


@pytest.mark.parametrize("text", [
    "Ramesh kooli savv rupeee",
    "Ramesh కూలీ सौ rupees",
    "రమేష్ కూలీ సౌ రూపాయలు",
    "रमेश कूली सौ rupees.",
])
def test_ramesh_kooli_sau_rupees(text):
    [row] = rows(text)
    assert (row["worker_name"], row["wage"], row["flag"]) == ("Ramesh", 100, "")


def test_ambiguous_kooli_spelling_requires_name_confirmation():
    [row] = rows("रमेश कोली सौ rupees.")
    assert (row["worker_name"], row["wage"], row["flag"]) == (
        "Ramesh", 100, "Confirm the worker's name and wage.",
    )
    workers = db.workers() + [{"id": 42, "name": "रमेश कोली", "aliases": [], "lang": "hi"}]
    [row] = extract_rows("रमेश कोली सौ rupees.", workers)
    assert (row["worker_id"], row["wage"], row["flag"]) == (42, 100, "")


def test_english_wages_match_transcribed_demo_names():
    expected = [
        ("Saraswati", 800, ""), ("Imran", 900, ""), ("Mary", 500, ""),
    ]
    for name_and_wage in ("sara swati, 800", "sir swati eight hundred"):
        heard = f"{name_and_wage}. imron nine hundred. mary five hundred."
        assert [(r["worker_name"], r["wage"], r["flag"]) for r in rows(heard)] == expected


@pytest.mark.parametrize("text", [
    "Ramesh 200",
    "Ramesh wages is 200",
    "Ramesh's wages are two hundred rupees",
    "रमेश वागेश is two hundred.",
])
def test_whole_wage_sentence_keeps_worker_and_amount(text):
    [row] = rows(text)
    assert (row["worker_name"], row["wage"], row["flag"]) == ("Ramesh", 200, "")


def test_transcribed_wage_keyword_preserves_known_full_names():
    workers = db.workers() + [{"id": 42, "name": "रमेश वागेश", "aliases": [], "lang": "hi"}]
    [row] = extract_rows("रमेश वागेश is two hundred.", workers)
    assert (row["worker_id"], row["wage"], row["flag"]) == (42, 200, "")


def test_english_wages_written_in_hindi_and_telugu_script():
    heard = "लक्ष्मी को सिक्स हंड्रेड। సరస్వతికి ఎయిట్ హండ్రెడ్. मेरी की fives hundred."
    assert [(r["worker_name"], r["wage"], r["flag"]) for r in rows(heard)] == [
        ("Lakshmi", 600, ""), ("Saraswati", 800, ""), ("Mary", 500, ""),
    ]


def test_unread_adjustment_is_flagged_for_review():
    [row] = rows("Lakshmi six hundred. advance unclear.")
    assert row["wage"] == 600 and row["advance"] == 0
    assert "Check the amount" in row["flag"]


def test_missing_wage_is_flagged():
    assert rows("Lakshmi ki advance 100")[0]["flag"] or rows("Lakshmi")[0]["flag"]
    assert rows("Lakshmi")[0]["flag"]


def test_unusual_wage_is_flagged():
    assert rows("Lakshmi 60000")[0]["flag"]
    assert rows("Lakshmi 60")[0]["flag"]


def test_small_counts_are_not_wages():
    r = rows("Lakshmi ko ek din ka 600")
    assert r[0]["wage"] == 600 and not r[0]["flag"]


def test_every_amount_was_spoken():
    """No amount may appear in a row unless it is in the transcript."""
    from app.normaliser import find_amounts
    text = "Mary 1200 paid 500, Imran 650 advance 150 kata 50"
    spoken = set(find_amounts(text))
    for row in rows(text):
        for field in ("wage", "advance", "deduction", "paid_today"):
            assert row[field] == 0 or row[field] in spoken


def test_adjustment_for_both_reaches_the_worker_named_before():
    from app import db
    from app.extraction import extract_rows
    rows = extract_rows("Ramesh 700 Lakshmi 600 dono ko 100 advance", db.selectable_workers())
    assert [(r["worker_name"], r["wage"], r["advance"]) for r in rows] == [("Ramesh", 700, 100), ("Lakshmi", 600, 100)]
    rows = extract_rows("Ramesh 700 advance 50, Lakshmi 600 both advance 100", db.selectable_workers())
    assert rows[0]["advance"] == 50                     # an amount already said is never overwritten
    rows = extract_rows("Lakshmi aur Ramesh dono ko 700", db.selectable_workers())
    assert [(r["wage"], r["advance"]) for r in rows] == [(700, 0), (700, 0)]


@pytest.mark.parametrize("heard,worker", [
    ("Laxmee", "Lakshmi"), ("Luxmi", "Lakshmi"), ("Rameshu", "Ramesh"), ("Ramish", "Ramesh"),
    ("Saraswathy", "Saraswati"), ("Imraan", "Imran"), ("Emran", "Imran"), ("Merry", "Mary"), ("Marie", "Mary"),
])
def test_misspelled_names_match_by_sound_and_ask_to_confirm(heard, worker):
    from app import db
    from app.extraction import extract_rows
    [row] = extract_rows(f"{heard} 600", db.selectable_workers(), by_sound=True)
    assert row["worker_name"] == worker and row["wage"] == 600
    assert row["flag"].startswith("Confirm the worker's name")
    # Without a fixed roster the heard name is kept as said.
    [row] = extract_rows(f"{heard} 600", db.selectable_workers())
    assert row["worker_name"] == heard


@pytest.mark.parametrize("text", ["Suresh 600", "many 600", "Lucky 600"])
def test_other_words_are_not_taken_for_a_worker(text):
    from app import db
    from app.extraction import extract_rows
    [row] = extract_rows(text, db.selectable_workers(), by_sound=True)
    assert row["worker_id"] is None


@pytest.mark.parametrize("text", ["Rameshji ko 700", "रमेशजी को 700", "Lakshmi gaaru ki 700"])
def test_honorifics_joined_to_a_name(text):
    from app import db
    from app.extraction import extract_rows
    [row] = extract_rows(text, db.selectable_workers())
    assert row["worker_id"] is not None and row["wage"] == 700 and not row["flag"]
