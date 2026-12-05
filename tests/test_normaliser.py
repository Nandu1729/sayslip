import pytest

from app.normaliser import find_amounts, parse_amount, spoken_amount

CASES = [
    # digits
    ("600", 600), ("₹600", 600), ("600/-", 600), ("1,200", 1200), ("Rs. 750", 750),
    ("६००", 600), ("౬౦౦", 600),
    # English
    ("six hundred", 600), ("seven hundred fifty", 750), ("seven hundred and fifty", 750),
    ("one thousand two hundred", 1200), ("twenty five", 25), ("nine hundred", 900),
    ("two thousand", 2000), ("eleven hundred", 1100),
    # Hindi, romanised
    ("saat sau", 700), ("paanch sau", 500), ("che sau pachaas", 650), ("ek hazaar", 1000),
    ("do hazaar paanch sau", 2500), ("barah sau", 1200), ("aath sau", 800),
    ("pachhattar", 75), ("ninyaanve", 99), ("6 sau", 600),
    # Hindi fractions
    ("saade saat sau", 750), ("sade paanch sau", 550), ("dedh sau", 150), ("dedh hazaar", 1500),
    ("dhai sau", 250), ("dhai hazaar", 2500), ("sawa do sau", 225), ("paune teen sau", 275),
    ("saade teen hazaar", 3500),
    # Hindi, Devanagari
    ("सात सौ", 700), ("साढ़े सात सौ", 750), ("डेढ़ हज़ार", 1500), ("ढाई सौ", 250), ("एक हजार", 1000),
    # Telugu, romanised (drafts: a native speaker should confirm)
    ("aidu vandalu", 500), ("aaru vandalu", 600), ("edu vandala yabhai", 750), ("nooru", 100),
    ("veyyi", 1000), ("veyyi rendu vandalu", 1200), ("ainooru", 500), ("rendu velu", 2000),
    # Telugu script
    ("ఏడు వందలు", 700), ("ఆరు వందలు", 600), ("వెయ్యి", 1000), ("ఐనూరు", 500), ("ఎనిమిది వందల యాభై", 850),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_amount(text, expected):
    assert parse_amount(text) == expected


def test_enough_cases():
    assert len(CASES) >= 40


def test_two_amounts_stay_separate():
    assert find_amounts("paanch sau saat sau") == [500, 700]
    assert find_amounts("600 100") == [600, 100]
    assert find_amounts("Lakshmi 600 advance 100") == [600, 100]


@pytest.mark.parametrize("separator", [".", ",", ";", "!", "?", "।", "॥"])
def test_punctuation_separates_amounts(separator):
    assert find_amounts(f"saat sau{separator} pachaas advance") == [700, 50]
    assert find_amounts(f"bees{separator} paanch") == [20, 5]


def test_only_the_preceding_tens_value_combines_with_a_unit():
    assert find_amounts("paanch sau das paanch") == [510, 5]
    assert find_amounts("200 aath") == [200, 8]
    assert find_amounts("paanch sau bees paanch") == [525]
    assert find_amounts("twenty and five") == [25]


def test_indian_digit_grouping_preserves_the_whole_amount():
    assert find_amounts("1,50,000") == [150000]
    assert find_amounts("१२,३४,५६७") == [1234567]
    assert find_amounts("1,50,000 2,500") == [150000, 2500]


def test_words_that_are_not_numbers():
    assert parse_amount("haan sahi hai") is None
    assert parse_amount("") is None
    assert parse_amount("so she gets paid") is None
    # A fraction word with no hundred or thousand is not a rupee amount.
    assert parse_amount("saade") is None


@pytest.mark.parametrize("text,expected", [
    ("sawa hazaar", [1250]),
    ("saade sau", [150]),
    ("1.5 hazaar", [1500]),
    ("१.००१ hazaar", [1001]),
    ("1.0001 hazaar", []),
    ("0.0 hazaar", [0]),
    ("do hazaar paanch hazaar", [2000, 5000]),
    ("do hazaar paanch sau teen hazaar", [2500, 3000]),
    ("do hazaar paanch sau pachaas", [2550]),
    ("do hazaar ainooru teen hazaar", [2500, 3000]),
    ("do hazaar twenty five thousand", [2000, 25000]),
    ("do hazaar sawa hazaar", [2000, 1250]),
    ("Ravi ko do hazaar saade", [2000]),
    ("one hundred twenty thousand", [120000]),
])
def test_fractions_and_thousands(text, expected):
    assert find_amounts(text) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("पाँच सौ छिहत्तर।", 576),
    ("आठ सौ बयालीस", 842),
    ("₹६७५", 675),
    ("రెండువేల ఐదొందల పదిహేను", 2515),
    ("ఆరువందల యాభైఐదు", 655),
    ("రెండున్నర వేలు", 2500),
    ("వెయ్యిన్నర", 1500),
    ("₹౭౮౦", 780),
    ("ఐదు hundred पचपन", 555),
    ("advance वन्द रूपयालू", 100),
])
def test_hindi_telugu_and_mixed_transcripts(text, expected):
    assert find_amounts(text) == [expected]


@pytest.mark.parametrize("lang", ["hi", "te"])
def test_spoken_wage_prompt_round_trips(lang):
    for wage in range(5001):
        assert find_amounts(spoken_amount(wage, lang)) == [wage]


def test_short_spoken_hundreds():
    from app.normaliser import find_amounts
    assert find_amounts("five fifty") == [550]
    assert find_amounts("nine fifty rupees advance two fifty") == [950, 250]
    assert find_amounts("six fifty five") == [655]
    assert find_amounts("twenty five") == [25]
