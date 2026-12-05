"""Wage sentences in one language and in mixes, one to three workers, as a recognizer writes them."""
import pytest

from app import db
from app.extraction import extract_rows

CASES = [
# single language, single worker
("Lakshmi six hundred",[("Lakshmi",600,0,0,0)]),
("Ramesh seven hundred and fifty rupees",[("Ramesh",750,0,0,0)]),
("Mary one thousand two hundred, paid five hundred",[("Mary",1200,0,0,500)]),
("लक्ष्मी को छह सौ रुपये",[("Lakshmi",600,0,0,0)]),
("रमेश को साढ़े सात सौ",[("Ramesh",750,0,0,0)]),
("इमरान की मजदूरी आठ सौ, एडवांस दो सौ",[("Imran",800,200,0,0)]),
("सरस्वती को पांच सौ, पचास काटे",[("Saraswati",500,0,50,0)]),
("లక్ష్మికి ఆరు వందలు",[("Lakshmi",600,0,0,0)]),
("రమేష్ కి ఏడు వందల యాభై",[("Ramesh",750,0,0,0)]),
("మేరీకి వెయ్యి రెండు వందలు, అడ్వాన్స్ రెండు వందలు",[("Mary",1200,200,0,0)]),
("ఇమ్రాన్ కూలీ ఎనిమిది వందలు, కోత వంద",[("Imran",800,0,100,0)]),
("Lakshmi ki aaru vandalu",[("Lakshmi",600,0,0,0)]),
("Ramesh ko saat sau pachaas",[("Ramesh",750,0,0,0)]),
("Saraswati ko dedh hazaar",[("Saraswati",1500,0,0,0)]),
("Imran ko dhai sau advance, mazdoori nau sau",[("Imran",900,250,0,0)]),
# single language, two workers
("Lakshmi six hundred. Ramesh seven hundred.",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0)]),
("Lakshmi and Ramesh seven hundred each",[("Lakshmi",700,0,0,0),("Ramesh",700,0,0,0)]),
("लक्ष्मी को छह सौ और रमेश को सात सौ",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0)]),
("लक्ष्मी और रमेश दोनों को सात सौ",[("Lakshmi",700,0,0,0),("Ramesh",700,0,0,0)]),
("లక్ష్మికి ఆరు వందలు, రమేష్ కి ఏడు వందలు",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0)]),
("లక్ష్మి మరియు రమేష్ ఇద్దరికీ ఏడు వందలు",[("Lakshmi",700,0,0,0),("Ramesh",700,0,0,0)]),
# mixed language, single worker
("Lakshmi ki six hundred, advance ek sau",[("Lakshmi",600,100,0,0)]),
("लक्ष्मी को six hundred, advance one hundred",[("Lakshmi",600,100,0,0)]),
("లక్ష్మికి six hundred, advance एक सौ",[("Lakshmi",600,100,0,0)]),
("Ramesh ku yedu vandalu, advance do sau",[("Ramesh",700,200,0,0)]),
("Mary ko twelve hundred, paanch sau diya",[("Mary",1200,0,0,500)]),
("रमेश को 700 rupees, 100 cutting",[("Ramesh",700,0,100,0)]),
("మేరీకి 900 rupees, advance 200",[("Mary",900,200,0,0)]),
("Imran को आठ सौ rupees, అడ్వాన్స్ వంద",[("Imran",800,100,0,0)]),
("Saraswati ki five fifty",[("Saraswati",550,0,0,0)]),
# mixed language, two and three workers
("లక్ష్మికి six hundred, advance एक सौ. रमेश को सात सौ.",[("Lakshmi",600,100,0,0),("Ramesh",700,0,0,0)]),
("Lakshmi ki six hundred, advance ek sau. Ramesh ku yedu vandalu. Mary twelve hundred.",[("Lakshmi",600,100,0,0),("Ramesh",700,0,0,0),("Mary",1200,0,0,0)]),
("रमेश को सात सौ, Lakshmi six hundred, మేరీకి వెయ్యి",[("Ramesh",700,0,0,0),("Lakshmi",600,0,0,0),("Mary",1000,0,0,0)]),
("Imran eight hundred advance two hundred, सरस्वती को पांच सौ पचास",[("Imran",800,200,0,0),("Saraswati",550,0,0,0)]),
("Lakshmi aur Ramesh dono ko seven hundred",[("Lakshmi",700,0,0,0),("Ramesh",700,0,0,0)]),
("Mary 900 Imran 800 dono ko 100 advance",[("Mary",900,100,0,0),("Imran",800,100,0,0)]),
("లక్ష్మికి 600, రమేష్ కి 700, ఇద్దరికీ అడ్వాన్స్ 100",[("Lakshmi",600,100,0,0),("Ramesh",700,100,0,0)]),
("Saraswati ko paanch sau, Imran ki enimidi vandalu, Mary nine hundred",[("Saraswati",500,0,0,0),("Imran",800,0,0,0),("Mary",900,0,0,0)]),
# recognizer-style output: digits, no punctuation, commas in numbers
("lakshmi 600 advance 100 ramesh 700",[("Lakshmi",600,100,0,0),("Ramesh",700,0,0,0)]),
("Mary 1,200 paid 500",[("Mary",1200,0,0,500)]),
("लक्ष्मी 600 रमेश 700 मैरी 1200",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0),("Mary",1200,0,0,0)]),
("లక్ష్మి 600 రమేష్ 700",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0)]),
("Lakshmi ₹600, Ramesh Rs. 700",[("Lakshmi",600,0,0,0),("Ramesh",700,0,0,0)]),
("Lakshmi 600 rupees no advance Ramesh 700 advance 50",[("Lakshmi",600,0,0,0),("Ramesh",700,50,0,0)]),
("Imran ko aath sau diye",[("Imran",800,0,0,0)]),
("Ramesh ko hazaar, teen sau advance, do sau kaata",[("Ramesh",1000,300,200,0)]),
("लक्ष्मी को सवा छह सौ",[("Lakshmi",625,0,0,0)]),
("रमेश को पौने आठ सौ",[("Ramesh",775,0,0,0)]),
("Mary ki thommidi vandalu, advance rendu vandalu",[("Mary",900,200,0,0)]),
("Lakshmi ki aidu vandala yabhai",[("Lakshmi",550,0,0,0)]),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_mixed_language_wage_sentence(text, expected):
    rows = extract_rows(text, db.selectable_workers())
    assert [(r["worker_name"], r["wage"], r["advance"], r["deduction"], r["paid_today"]) for r in rows] == expected
    assert not any(r["flag"] for r in rows)
