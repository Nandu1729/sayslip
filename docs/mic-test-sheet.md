# Microphone test sheet

Read each line into the contractor microphone in Chrome at `localhost:8000/contractor`, then compare the draft rows with the expected column. The same sentences pass as text in `tests/test_mixed.py`, so a wrong row here points at the recognizer hearing it differently, not at the wage rules. Note what the live transcript showed for any line that fails.

Demo workers: Lakshmi, Ramesh, Saraswati, Imran, Mary.

## One language, one worker

| Say | Expect |
|---|---|
| Lakshmi six hundred | Lakshmi ₹600 |
| Mary one thousand two hundred, paid five hundred | Mary ₹1,200, paid today ₹500 |
| रमेश को साढ़े सात सौ | Ramesh ₹750 |
| इमरान की मजदूरी आठ सौ, एडवांस दो सौ | Imran ₹800, advance ₹200 |
| లక్ష్మికి ఆరు వందలు | Lakshmi ₹600 |
| ఇమ్రాన్ కూలీ ఎనిమిది వందలు, కోత వంద | Imran ₹800, deduction ₹100 |

## One language, two workers

| Say | Expect |
|---|---|
| Lakshmi six hundred. Ramesh seven hundred. | Lakshmi ₹600, Ramesh ₹700 |
| Lakshmi and Ramesh seven hundred each | Lakshmi ₹700, Ramesh ₹700 |
| लक्ष्मी को छह सौ और रमेश को सात सौ | Lakshmi ₹600, Ramesh ₹700 |
| లక్ష్మికి ఆరు వందలు, రమేష్ కి ఏడు వందలు | Lakshmi ₹600, Ramesh ₹700 |

## Mixed languages

| Say | Expect |
|---|---|
| Lakshmi ki six hundred, advance ek sau | Lakshmi ₹600, advance ₹100 |
| Ramesh ku yedu vandalu, advance do sau | Ramesh ₹700, advance ₹200 |
| Mary ko twelve hundred, paanch sau diya | Mary ₹1,200, paid today ₹500 |
| లక్ష్మికి six hundred, advance एक सौ. रमेश को सात सौ. | Lakshmi ₹600 advance ₹100, Ramesh ₹700 |
| Lakshmi ki six hundred, advance ek sau. Ramesh ku yedu vandalu. Mary twelve hundred. | Lakshmi ₹600 advance ₹100, Ramesh ₹700, Mary ₹1,200 |
| Mary nine hundred, Imran eight hundred, dono ko ek sau advance | Mary ₹900 advance ₹100, Imran ₹800 advance ₹100 |
| Saraswati ko paanch sau, Imran ki enimidi vandalu, Mary nine hundred | Saraswati ₹500, Imran ₹800, Mary ₹900 |

## Worker replies (on the worker's call)

| Say | Expect |
|---|---|
| haan / avunu / yes | Moves forward, or seals |
| nahi, aath sau / kaadu, enimidi vandalu / no, eight hundred | Dispute with ₹800 claimed |
| The wage amount itself, for wages above ₹1,000 | Seals |
| kya? / phir se boliye | Prompt repeats, nothing seals |
| Say nothing | Prompt repeats, then "meet in person" after three tries |
