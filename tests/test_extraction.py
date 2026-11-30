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
