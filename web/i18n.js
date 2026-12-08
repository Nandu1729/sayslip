export const languages = { en: "English", hi: "हिन्दी", te: "తెలుగు" };
export const languageCodes = { en: "en-IN", hi: "hi-IN", te: "te-IN" };
const languageIndex = { en: 0, hi: 1, te: 2 };
const storageKey = "sayslip-language";

const strings = {
  language: ["Language", "भाषा", "భాష"],
  tagline: ["A wage receipt you can hear", "मज़दूरी की रसीद, सुनकर", "విని తెలుసుకునే కూలీ రసీదు"],
  contractor: ["Contractor", "ठेकेदार", "కాంట్రాక్టర్"],
  worker: ["Worker", "कामगार", "కార్మికులు"],
  builder: ["Builder", "बिल्डर", "బిల్డర్"],
  wage: ["Wage", "मज़दूरी", "కూలీ"],
  advance: ["Advance", "एडवांस", "అడ్వాన్స్"],
  deduction: ["Deduction", "कटौती", "కోత"],
  paid: ["Paid today", "आज दिया", "ఈ రోజు చెల్లించింది"],
  none: ["No advance or deduction", "एडवांस या कटौती नहीं", "అడ్వాన్స్ లేదా కోత లేదు"],
  draft: ["Draft", "मसौदा", "ముసాయిదా"],
  sent: ["Waiting for answer", "जवाब का इंतज़ार", "జవాబు కోసం వేచి ఉంది"],
  confirmed: ["Sealed", "पुष्टि हुई", "నిర్ధారించబడింది"],
  disputed: ["Needs fixing", "सुधार ज़रूरी", "సరిచేయాలి"],
  needs_follow_up: ["Meet in person", "आमने-सामने मिलें", "నేరుగా కలవండి"],
  escalated: ["Escalated", "बिल्डर के पास", "బిల్డర్‌కు పంపబడింది"],
  open: ["Open", "खुला", "పరిష్కారం కావాలి"],
  resolved: ["Fixed", "सुधार हुआ", "సరిచేయబడింది"],
  requestFailed: ["Something went wrong. Try again.", "कुछ गड़बड़ हुई। फिर कोशिश करें।", "ఏదో సమస్య వచ్చింది. మళ్లీ ప్రయత్నించండి."],
  pageHome: ["She cannot read the register. She can hear it.", "रजिस्टर पढ़ना मुश्किल है। मज़दूरी सुनना आसान है।", "రిజిస్టర్ చదవలేకపోయినా కూలీ వివరాలు వినవచ్చు."],
  homeIntro: ["A contractor speaks the day’s wages. Workers hear their own amounts and confirm them or raise a dispute by voice.", "ठेकेदार दिन की मज़दूरी बोलता है। कामगार अपनी रकम सुनकर बोलकर पुष्टि करते हैं या आपत्ति दर्ज करते हैं।", "కాంట్రాక్టర్ రోజు కూలీ మొత్తాలను చెబుతారు. కార్మికులు తమ మొత్తం విని, మాటతో నిర్ధారిస్తారు లేదా అభ్యంతరం చెబుతారు."],
  homeContractor: ["Say the names and amounts to create wage rows.", "मज़दूरी दर्ज करने के लिए नाम और रकम बोलें।", "కూలీ వివరాలు నమోదు చేయడానికి పేర్లు, మొత్తాలు చెప్పండి."],
  homeWorker: ["Open a wage call after the contractor sends it. Choose a language before answering.", "ठेकेदार के भेजने के बाद कॉल खोलें। जवाब देने से पहले भाषा चुनें।", "కాంట్రాక్టర్ పంపిన తర్వాత కూలీ కాల్ తెరవండి. జవాబు చెప్పే ముందు భాష ఎంచుకోండి."],
  homeBuilder: ["Review sealed, disputed and pending wage days and verify each seal.", "पुष्टि हुई, विवादित और लंबित मज़दूरी देखें और रिकॉर्ड की जाँच करें।", "నిర్ధారించిన, వివాదంలో ఉన్న, పెండింగ్ కూలీ వివరాలను చూసి రికార్డులను తనిఖీ చేయండి."],
  openContractor: ["Open contractor", "ठेकेदार का पेज खोलें", "కాంట్రాక్టర్ పేజీ తెరవండి"],
  openBuilder: ["Open builder", "बिल्डर का पेज खोलें", "బిల్డర్ పేజీ తెరవండి"],
  openPhone: ["Open {name}’s phone", "{name} का फ़ोन खोलें", "{name} ఫోన్ తెరవండి"],
  quickStart: ["Try the whole flow", "पूरी प्रक्रिया आज़माएँ", "మొత్తం ప్రక్రియ ప్రయత్నించండి"],
  stepCapture: ["Open the contractor page and use the microphone or a sample.", "ठेकेदार के पेज पर माइक या उदाहरण इस्तेमाल करें।", "కాంట్రాక్టర్ పేజీ తెరిచి మైక్ లేదా ఉదాహరణ వాడండి."],
  stepSend: ["Send the wage rows and open a worker’s phone.", "मज़दूरी की पंक्तियाँ भेजें और किसी कामगार का फ़ोन खोलें।", "కూలీ వివరాలు పంపి కార్మికుడి ఫోన్ తెరవండి."],
  stepAnswer: ["Answer, choose the call language, and say yes twice to confirm the wage.", "कॉल उठाएँ, भाषा चुनें और मज़दूरी की पुष्टि के लिए दो बार हाँ कहें।", "కాల్ ఎత్తి, భాష ఎంచుకుని, కూలీ నిర్ధారించడానికి రెండుసార్లు అవును చెప్పండి."],
  stepDispute: ["Try saying no with a different amount on another worker’s phone to raise a dispute.", "दूसरे कामगार के फ़ोन पर नहीं कहकर दूसरी रकम बोलें और आपत्ति दर्ज करें।", "మరో కార్మికుడి ఫోన్‌లో కాదు అని వేరే మొత్తం చెప్పి అభ్యంతరం నమోదు చేయండి."],
  voiceTip: ["Use Chrome for voice, or try the demo buttons.", "आवाज़ के लिए Chrome या डेमो बटन इस्तेमाल करें।", "మాట్లాడటానికి Chrome లేదా డెమో బటన్లు వాడండి."],
  status: ["Status", "स्थिति", "స్థితి"],
  checking: ["Checking…", "जाँच हो रही है…", "తనిఖీ చేస్తున్నాం…"],
  reset: ["Reset demo data", "डेमो डेटा मिटाएँ", "డెమో డేటా తొలగించండి"],
  resetAsk: ["This deletes all {n} wage lines. A backup copy is kept. Type RESET to continue.", "इससे सभी {n} मज़दूरी पंक्तियाँ मिट जाएँगी। एक बैकअप रखा जाएगा। आगे बढ़ने के लिए RESET लिखें।", "దీనితో మొత్తం {n} కూలీ వివరాలు తొలగిపోతాయి. ఒక బ్యాకప్ ఉంచబడుతుంది. కొనసాగడానికి RESET అని టైప్ చేయండి."],
  resetCancelled: ["Nothing was deleted.", "कुछ नहीं मिटाया गया।", "ఏదీ తొలగించబడలేదు."],
  resetNote: ["For starting a demo again. Deletes every wage line after you type RESET, and keeps a backup copy.", "डेमो फिर से शुरू करने के लिए। RESET लिखने के बाद हर मज़दूरी पंक्ति मिटती है, और एक बैकअप रखा जाता है।", "డెమోను మళ్లీ ప్రారంభించడానికి. RESET అని టైప్ చేసిన తర్వాత అన్ని కూలీ వివరాలు తొలగిపోతాయి, ఒక బ్యాకప్ ఉంచబడుతుంది."],
  historyTitle: ["Your wage days", "आपकी मज़दूरी के दिन", "మీ కూలీ రోజులు"],
  historyOwed: ["Still owed to you from confirmed days", "पुष्टि हुए दिनों का आपका बकाया", "నిర్ధారించిన రోజుల నుంచి మీకు రావలసింది"],
  historyHear: ["Hear it", "सुनें", "వినండి"],
  historySummary: ["{sealed} days confirmed · {disputed} disputed", "{sealed} दिन पुष्टि हुए · {disputed} पर आपत्ति", "{sealed} రోజులు నిర్ధారించబడ్డాయి · {disputed} పై అభ్యంతరం"],
  historyToday: ["this call", "यह कॉल", "ఈ కాల్"],
  historyClaimed: ["You said {amount}", "आपने {amount} बताया", "మీరు {amount} అని చెప్పారు"],
  workerDisputed: ["You disputed", "आपने आपत्ति की", "మీరు అభ్యంతరం చెప్పారు"],
  workerEscalated: ["Sent to the builder", "बिल्डर को भेजा गया", "బిల్డర్‌కు పంపబడింది"],
  sampleDays: ["Add sample past days", "पिछले दिनों का नमूना जोड़ें", "గత రోజుల నమూనా జోడించండి"],
  sampleDaysNote: ["Adds six confirmed past days for each demo worker, so the worker’s wage history has something to show.", "हर डेमो कामगार के लिए पिछले छह पुष्टि हुए दिन जोड़ता है, ताकि मज़दूरी का इतिहास दिखे।", "ప్రతి డెమో కార్మికుడికి గత ఆరు నిర్ధారించిన రోజులు జోడిస్తుంది, కాబట్టి కూలీ చరిత్ర కనిపిస్తుంది."],
  sampleDaysDone: ["Added {n} past wage days.", "पिछले {n} मज़दूरी दिन जोड़े।", "గత {n} కూలీ రోజులు జోడించబడ్డాయి."],
  demoTools: ["Demo tools", "डेमो टूल्स", "డెమో టూల్స్"],
  removeAsk: ["Remove the draft for {name} ({amount})?", "{name} ({amount}) का मसौदा हटाएँ?", "{name} ({amount}) ముసాయిదాను తొలగించాలా?"],
  resetDone: ["Demo data cleared.", "डेमो डेटा मिट गया।", "డెమో డేటా తొలగించబడింది."],
  event: ["Team NS · India Runs on Voice · Livelihoods and small business", "टीम NS · India Runs on Voice · आजीविका और छोटे व्यवसाय", "టీమ్ NS · India Runs on Voice · జీవనోపాధి, చిన్న వ్యాపారాలు"],
  speechBrowser: ["Speech uses your browser.", "आवाज़ के लिए आपका ब्राउज़र इस्तेमाल होता है।", "వాయిస్ కోసం మీ బ్రౌజర్ ఉపయోగించబడుతుంది."],
  speechServer: ["Speech uses Sarvam.", "आवाज़ के लिए Sarvam इस्तेमाल होता है।", "వాయిస్ కోసం Sarvam ఉపయోగించబడుతుంది."],
  speechLocal: ["Mixed-language dictation runs on this server.", "मिश्रित भाषा की पहचान इसी सर्वर पर होती है।", "మిశ్రమ భాష గుర్తింపు ఈ సర్వర్‌లోనే జరుగుతుంది."],
  mixedMic: ["You can mix Hindi, Telugu, and English while speaking.", "आप बोलते समय हिंदी, तेलुगु और अंग्रेज़ी मिला सकते हैं।", "మీరు మాట్లాడేటప్పుడు హిందీ, తెలుగు, ఇంగ్లీష్ కలిపి మాట్లాడవచ్చు."],
  browserMicLimit: ["The browser microphone follows the page language. Type to enter mixed languages here.", "ब्राउज़र का माइक पेज की भाषा पहचानता है। मिश्रित भाषा के लिए लिखें।", "బ్రౌజర్ మైక్ పేజీ భాషను గుర్తిస్తుంది. మిశ్రమ భాషలో నమోదు చేయడానికి టైప్ చేయండి."],
  speechNoKey: ["Sarvam key is missing. Speech uses your browser.", "Sarvam की कुंजी उपलब्ध नहीं है। आवाज़ के लिए ब्राउज़र इस्तेमाल होगा।", "Sarvam కీ లేదు. వాయిస్ కోసం బ్రౌజర్ ఉపయోగించబడుతుంది."],
  saybackLimit: ["Workers say back amounts above {amount} before sealing.", "कामगार पुष्टि से पहले {amount} से ज़्यादा की रकम दोहराते हैं।", "{amount} కంటే ఎక్కువ మొత్తాన్ని నిర్ధారించే ముందు కార్మికులు తిరిగి చెబుతారు."],
  noCalls: ["No calls waiting yet.", "अभी कोई कॉल बाकी नहीं है।", "ప్రస్తుతం కాల్‌లు ఏవీ లేవు."],
  sayWages: ["Say today’s wages", "आज की मज़दूरी बोलें", "ఈ రోజు కూలీ వివరాలు చెప్పండి"],
  example: ["Example", "उदाहरण", "ఉదాహరణ"],
  engine: ["Recognizer:", "पहचानने वाला:", "గుర్తించేది:"],
  engine_both: ["Offline and Chrome, keep the better one (recommended)", "ऑफ़लाइन और Chrome, बेहतर वाला रखें (सुझाया गया)", "ఆఫ్‌లైన్, Chrome రెండూ, మెరుగైనది ఉంచండి (సిఫార్సు)"],
  engine_browser: ["Chrome only (faster, needs internet)", "सिर्फ़ Chrome (तेज़, इंटरनेट चाहिए)", "Chrome మాత్రమే (వేగం, ఇంటర్నెట్ కావాలి)"],
  engine_offline: ["Offline only (no internet)", "सिर्फ़ ऑफ़लाइन (बिना इंटरनेट)", "ఆఫ్‌లైన్ మాత్రమే (ఇంటర్నెట్ లేకుండా)"],
  engine_both_sarvam: ["Sarvam and Chrome, keep the better one (recommended)", "Sarvam और Chrome, बेहतर वाला रखें (सुझाया गया)", "Sarvam, Chrome రెండూ, మెరుగైనది ఉంచండి (సిఫార్సు)"],
  engine_offline_sarvam: ["Sarvam only (needs internet)", "सिर्फ़ Sarvam (इंटरनेट चाहिए)", "Sarvam మాత్రమే (ఇంటర్నెట్ కావాలి)"],
  otherHeard: ["The other recognizer heard:", "दूसरे पहचानने वाले ने सुना:", "మరో గుర్తించేది విన్నది:"],
  useOther: ["Use this instead", "इसे इस्तेमाल करें", "దీన్ని వాడండి"],
  micHint: ["Tap, speak, tap again to finish", "दबाएँ, बोलें, फिर बंद करने के लिए दबाएँ", "నొక్కి మాట్లాడండి, ముగించడానికి మళ్లీ నొక్కండి"],
  speak: ["Speak", "बोलें", "మాట్లాడండి"],
  finish: ["Tap to finish", "बंद करने के लिए दबाएँ", "ముగించడానికి నొక్కండి"],
  listen: ["Listening… speak now", "सुन रहे हैं… बोलें", "వింటున్నాం… మాట్లాడండి"],
  saying: ["Speaking…", "बता रहे हैं…", "చెబుతున్నాం…"],
  thinking: ["One moment…", "एक क्षण…", "ఒక్క క్షణం…"],
  transcribing: ["Transcribing…", "बोली हुई बात लिख रहे हैं…", "మాటలను రాస్తున్నాం…"],
  transcriptPlaceholder: ["Your wage summary will appear here.", "मज़दूरी का सारांश यहाँ दिखेगा।", "కూలీ సారాంశం ఇక్కడ కనిపిస్తుంది."],
  noMic: ["No microphone? Use a sample or type", "माइक नहीं है? उदाहरण चुनें या लिखें", "మైక్ లేదా? ఉదాహరణ ఎంచుకోండి లేదా టైప్ చేయండి"],
  typeWage: ["Type a wage sentence", "मज़दूरी का वाक्य लिखें", "కూలీ వివరాలు టైప్ చేయండి"],
  add: ["Add", "जोड़ें", "జోడించండి"],
  silence: ["Nothing was heard. Try again.", "कुछ सुनाई नहीं दिया। फिर बोलें।", "ఏమీ వినిపించలేదు. మళ్లీ మాట్లాడండి."],
  noRows: ["No worker name or amount was heard.", "किसी कामगार का नाम या रकम सुनाई नहीं दी।", "కార్మికుడి పేరు లేదా మొత్తం వినిపించలేదు."],
  rowsReady: ["Wage rows are ready to review.", "मज़दूरी की पंक्तियाँ जाँचने के लिए तैयार हैं।", "కూలీ వివరాలు తనిఖీ చేయడానికి సిద్ధంగా ఉన్నాయి."],
  rowsCheck: ["Check the highlighted wage rows.", "चिह्नित मज़दूरी की पंक्तियाँ जाँचें।", "గుర్తించిన కూలీ వివరాలను తనిఖీ చేయండి."],
  workerName: ["Worker name", "कामगार का नाम", "కార్మికుడి పేరు"],
  enterName: ["Enter the worker’s name", "कामगार का नाम लिखें", "కార్మికుడి పేరు రాయండి"],
  demoWorkers: ["Demo workers: {names}", "डेमो कामगार: {names}", "డెమో కార్మికులు: {names}"],
  chooseDemoWorker: ["Choose a demo worker", "डेमो कामगार चुनें", "డెమో కార్మికుడిని ఎంచుకోండి"],
  checkAdjustment: ["Check the advance, deduction or cash amount.", "अग्रिम, कटौती या नकद राशि जाँचें।", "అడ్వాన్స్, కోత లేదా నగదు మొత్తాన్ని సరిచూడండి."],
  confirmNameWage: ["Confirm name and wage", "नाम और मज़दूरी की पुष्टि करें", "పేరు, కూలీని నిర్ధారించండి"],
  wageRequired: ["Enter the wage before confirming.", "पुष्टि से पहले मज़दूरी लिखें।", "నిర్ధారించే ముందు కూలీ మొత్తాన్ని రాయండి."],
  correct: ["It is correct", "यह सही है", "ఇది సరైనది"],
  said: ["{name} said", "{name} ने कहा", "{name} చెప్పారు"],
  claimed: ["Claimed {amount}", "बताई गई रकम {amount}", "చెప్పిన మొత్తం {amount}"],
  fix: ["Change to {amount} and read again", "{amount} करें और फिर सुनाएँ", "{amount}కి మార్చి మళ్లీ చదవండి"],
  resend: ["Read again to {name}", "{name} को फिर सुनाएँ", "{name}కు మళ్లీ చదవండి"],
  remove: ["Remove", "हटाएँ", "తొలగించండి"],
  tooLong: ["That was too long. Say the wages in smaller groups.", "यह बहुत लंबा था। मज़दूरी छोटे हिस्सों में बोलें।", "ఇది చాలా పొడవుగా ఉంది. కూలీ వివరాలను చిన్న భాగాలుగా చెప్పండి."],
  tooLarge: ["That amount is too large. Check it.", "यह रकम बहुत बड़ी है। जाँच लें।", "ఈ మొత్తం చాలా పెద్దది. సరిచూడండి."],
  wholeRupees: ["Enter whole rupees.", "पूरे रुपये लिखें।", "పూర్తి రూపాయల్లో నమోదు చేయండి."],
  showQr: ["Show QR", "QR दिखाएँ", "QR చూపించండి"],
  qrTitle: ["Scan to open {name}’s wage call", "{name} का मज़दूरी कॉल खोलने के लिए स्कैन करें", "{name} కూలీ కాల్ తెరవడానికి స్కాన్ చేయండి"],
  qrLocal: ["A phone cannot open “localhost”. On this Mac run: ipconfig getifaddr en0. Then open https://<that address>:8443/contractor in this browser, accept the warning, and show the QR again. The phone must be on the same Wi-Fi.", "फ़ोन “localhost” नहीं खोल सकता। इस Mac पर चलाएँ: ipconfig getifaddr en0. फिर इसी ब्राउज़र में https://<वह पता>:8443/contractor खोलें, चेतावनी स्वीकार करें और QR फिर दिखाएँ। फ़ोन उसी Wi-Fi पर होना चाहिए।", "ఫోన్ “localhost” ను తెరవలేదు. ఈ Mac లో అమలు చేయండి: ipconfig getifaddr en0. తర్వాత ఇదే బ్రౌజర్‌లో https://<ఆ చిరునామా>:8443/contractor తెరిచి, హెచ్చరికను అంగీకరించి, QR ను మళ్లీ చూపండి. ఫోన్ అదే Wi-Fi లో ఉండాలి."],
  qrHttp: ["The phone can open this link, but its microphone needs HTTPS. Open https://{host}:8443/contractor here instead, accept the warning, and show the QR again. Reply buttons work either way.", "फ़ोन यह लिंक खोल सकता है, पर माइक के लिए HTTPS चाहिए। यहाँ https://{host}:8443/contractor खोलें, चेतावनी स्वीकार करें और QR फिर दिखाएँ। जवाब के बटन दोनों तरह काम करते हैं।", "ఫోన్ ఈ లింక్ తెరవగలదు, కానీ మైక్‌కు HTTPS అవసరం. ఇక్కడ https://{host}:8443/contractor తెరిచి, హెచ్చరికను అంగీకరించి, QR ను మళ్లీ చూపండి. జవాబు బటన్లు ఏ విధంగానైనా పనిచేస్తాయి."],
  qrPhoneWarning: ["On the phone, the browser warns that the connection is not private. Tap Advanced, then Proceed. This is the demo’s own certificate.", "फ़ोन पर ब्राउज़र चेतावनी देगा कि कनेक्शन निजी नहीं है। Advanced दबाएँ, फिर Proceed. यह डेमो का अपना प्रमाणपत्र है।", "ఫోన్‌లో కనెక్షన్ ప్రైవేట్ కాదని బ్రౌజర్ హెచ్చరిస్తుంది. Advanced నొక్కి, తర్వాత Proceed నొక్కండి. ఇది డెమో యొక్క సొంత సర్టిఫికేట్."],
  qrFailed: ["The QR code could not load. Restart Sayslip so it runs the latest version, then try again. Copy link still works.", "QR कोड लोड नहीं हुआ। Sayslip को दोबारा शुरू करें ताकि नया संस्करण चले, फिर कोशिश करें। लिंक कॉपी अब भी काम करता है।", "QR కోడ్ లోడ్ కాలేదు. తాజా వెర్షన్ నడిచేలా Sayslip ను మళ్లీ ప్రారంభించి, మళ్లీ ప్రయత్నించండి. లింక్ కాపీ ఇప్పటికీ పనిచేస్తుంది."],
  whatsapp: ["WhatsApp", "WhatsApp", "WhatsApp"],
  shareText: ["{name}, your wage for today is ready to hear. Open this link:", "{name}, आज की मज़दूरी सुनने के लिए यह लिंक खोलें:", "{name}, ఈ రోజు కూలీ వినడానికి ఈ లింక్ తెరవండి:"],
  close: ["Close", "बंद करें", "మూసివేయండి"],
  exportCsv: ["Download register", "रजिस्टर डाउनलोड करें", "రిజిస్టర్ డౌన్‌లోడ్ చేయండి"],
  exportNote: ["Every sent wage line with its seal, as a spreadsheet file.", "भेजी गई हर मज़दूरी और उसकी मुहर, स्प्रेडशीट फ़ाइल में।", "పంపిన ప్రతి కూలీ వివరం, దాని సీల్‌తో, స్ప్రెడ్‌షీట్ ఫైల్‌గా."],
  copy: ["Copy link", "लिंक कॉपी करें", "లింక్ కాపీ చేయండి"],
  review: ["Check and send", "जाँचें और भेजें", "తనిఖీ చేసి పంపండి"],
  send: ["Send wage calls ({n})", "मज़दूरी के कॉल भेजें ({n})", "కూలీ కాల్‌లు పంపండి ({n})"],
  sendSingle: ["Send wage call", "मज़दूरी का कॉल भेजें", "కూలీ కాల్ పంపండి"],
  fixFirst: ["Fix the highlighted rows before sending all calls.", "सभी कॉल भेजने से पहले चिह्नित पंक्तियाँ ठीक करें।", "అన్ని కాల్‌లు పంపే ముందు గుర్తించిన వివరాలను సరిచేయండి."],
  sentCalls: ["Wage calls sent ({n}).", "मज़दूरी के कॉल भेज दिए ({n})।", "కూలీ కాల్‌లు పంపబడ్డాయి ({n})."],
  fixed: ["Corrected and sent again.", "सुधारकर दोबारा भेज दिया।", "సరిచేసి మళ్లీ పంపాం."],
  sentAgain: ["Sent again.", "दोबारा भेज दिया।", "మళ్లీ పంపాం."],
  copied: ["Link copied. Open it on the worker’s phone.", "लिंक कॉपी हो गया। इसे कामगार के फ़ोन पर खोलें।", "లింక్ కాపీ అయింది. కార్మికుడి ఫోన్‌లో తెరవండి."],
  ambiguous: ["More than one amount heard. Check the wage.", "एक से ज़्यादा रकम सुनाई दी। मज़दूरी जाँचें।", "ఒకటి కంటే ఎక్కువ మొత్తాలు వినిపించాయి. కూలీ మొత్తం తనిఖీ చేయండి."],
  noWage: ["No wage heard for this worker.", "इस कामगार की मज़दूरी सुनाई नहीं दी।", "ఈ కార్మికుడి కూలీ మొత్తం వినిపించలేదు."],
  unusual: ["{amount} looks unusual for a day’s wage. Check it.", "{amount} दिन की मज़दूरी के लिए असामान्य है। जाँचें।", "రోజు కూలీకి {amount} అసాధారణంగా ఉంది. తనిఖీ చేయండి."],
  exceedsWage: ["Advance, deduction and cash exceed the wage.", "एडवांस, कटौती और नकद का जोड़ मज़दूरी से ज़्यादा है।", "అడ్వాన్స్, కోత, నగదు కలిపి కూలీ కంటే ఎక్కువగా ఉన్నాయి."],
  duplicateLine: ["This worker already has a wage line for this day.", "इस कामगार की आज की मज़दूरी पहले से दर्ज है।", "ఈ కార్మికుడి కూలీ ఈ రోజుకు ఇప్పటికే నమోదైంది."],
  startFailed: ["The page could not start. Reload it. If that does not help, restart Sayslip.", "पेज शुरू नहीं हो सका। पेज रीलोड करें। फिर भी न चले तो Sayslip दोबारा शुरू करें।", "పేజీ ప్రారంభం కాలేదు. పేజీని రీలోడ్ చేయండి. అయినా పనిచేయకపోతే Sayslip ను మళ్లీ ప్రారంభించండి."],
  micBlocked: ["The microphone is blocked. Click the icon left of the address, set Microphone to Allow and reload. On a Mac also check System Settings, Privacy & Security, Microphone, and turn on Chrome.", "माइक ब्लॉक है। पते के बाईं ओर के आइकन पर क्लिक करें, Microphone को Allow करें और पेज रीलोड करें। Mac पर System Settings, Privacy & Security, Microphone में Chrome चालू करें।", "మైక్ బ్లాక్ అయింది. చిరునామాకు ఎడమవైపు ఉన్న ఐకాన్ నొక్కి, Microphone ను Allow చేసి పేజీని రీలోడ్ చేయండి. Mac లో System Settings, Privacy & Security, Microphone లో Chrome ను ఆన్ చేయండి."],
  micMissing: ["No microphone was found. Connect one or choose it in the system sound settings, then reload.", "कोई माइक नहीं मिला। माइक जोड़ें या सिस्टम की साउंड सेटिंग में चुनें, फिर रीलोड करें।", "మైక్ కనబడలేదు. మైక్ కనెక్ట్ చేయండి లేదా సిస్టమ్ సౌండ్ సెట్టింగ్స్‌లో ఎంచుకుని, పేజీని రీలోడ్ చేయండి."],
  micBusy: ["Another app is using the microphone. Close Zoom, Meet or other recording apps and try again.", "कोई दूसरा ऐप माइक इस्तेमाल कर रहा है। Zoom, Meet या रिकॉर्डिंग ऐप बंद करके फिर कोशिश करें।", "మరో యాప్ మైక్‌ను ఉపయోగిస్తోంది. Zoom, Meet లేదా రికార్డింగ్ యాప్‌లను మూసి మళ్లీ ప్రయత్నించండి."],
  micNetwork: ["The browser’s speech service could not be reached. Check the internet connection, or type the wages.", "ब्राउज़र की स्पीच सेवा तक नहीं पहुँच सके। इंटरनेट जाँचें या मज़दूरी लिखें।", "బ్రౌజర్ స్పీచ్ సేవను చేరలేకపోయాం. ఇంటర్నెట్ తనిఖీ చేయండి లేదా కూలీ వివరాలు టైప్ చేయండి."],
  micSlow: ["The offline recognizer is too slow on this computer. The microphone now uses the browser’s recognizer. Try again.", "इस कंप्यूटर पर ऑफ़लाइन पहचान बहुत धीमी है। अब माइक ब्राउज़र की पहचान इस्तेमाल करेगा। फिर कोशिश करें।", "ఈ కంప్యూటర్‌లో ఆఫ్‌లైన్ గుర్తింపు చాలా నెమ్మదిగా ఉంది. ఇప్పుడు మైక్ బ్రౌజర్ గుర్తింపును ఉపయోగిస్తుంది. మళ్లీ ప్రయత్నించండి."],
  micError: ["Microphone unavailable. Allow access or use a sample or typed input.", "माइक उपलब्ध नहीं है। अनुमति दें या उदाहरण या लिखकर इस्तेमाल करें।", "మైక్ అందుబాటులో లేదు. అనుమతి ఇవ్వండి లేదా ఉదాహరణ లేదా టైప్ చేయండి."],
  micSecure: ["The microphone needs HTTPS or localhost.", "माइक के लिए HTTPS या localhost चाहिए।", "మైక్ కోసం HTTPS లేదా localhost అవసరం."],
  micLanguageError: ["Speech recognition is unavailable for this language on this device.", "इस डिवाइस पर इस भाषा की आवाज़ पहचान उपलब्ध नहीं है।", "ఈ పరికరంలో ఈ భాషకు మాటల గుర్తింపు అందుబాటులో లేదు."],
  audioUnavailable: ["Audio is unavailable in this language on this device.", "इस डिवाइस पर इस भाषा की आवाज़ उपलब्ध नहीं है।", "ఈ పరికరంలో ఈ భాషలో ఆడియో అందుబాటులో లేదు."],
  replay: ["Play again", "फिर सुनें", "మళ్లీ వినండి"],
  invalidLink: ["This wage link is invalid.", "मज़दूरी का यह लिंक मान्य नहीं है।", "ఈ కూలీ లింక్ చెల్లదు."],
  expiredLink: ["This link expired. Ask the contractor to send it again.", "लिंक की अवधि खत्म हो गई। ठेकेदार से दोबारा भेजने को कहें।", "ఈ లింక్ గడువు ముగిసింది. కాంట్రాక్టర్‌ను మళ్లీ పంపమని అడగండి."],
  negative: ["Amounts cannot be negative.", "रकम ऋणात्मक नहीं हो सकती।", "మొత్తాలు ప్రతికూలంగా ఉండకూడదు."],
  dashboardTitle: ["Wage days on your site", "आपकी साइट पर मज़दूरी का रिकॉर्ड", "మీ సైట్‌లో కూలీ వివరాలు"],
  dashboardIntro: ["Workers confirm their own wage lines by voice.", "कामगार अपनी मज़दूरी की पुष्टि बोलकर करते हैं।", "కార్మికులు తమ కూలీ వివరాలను మాటతో నిర్ధారిస్తారు."],
  proof: ["Proof", "रिकॉर्ड की जाँच", "రికార్డుల తనిఖీ"],
  proofNote: ["Check every seal for changes to the recorded amounts.", "दर्ज रकम में बदलाव की जाँच करें।", "నమోదైన మొత్తాలు మారాయో లేదో తనిఖీ చేయండి."],
  verify: ["Verify all seals", "सभी रिकॉर्ड जाँचें", "అన్ని నిర్ధారిత రికార్డులను తనిఖీ చేయండి"],
  verified: ["✓ Records checked ({n}). No changes found.", "✓ रिकॉर्ड जाँचे गए ({n})। कोई बदलाव नहीं मिला।", "✓ రికార్డులు తనిఖీ చేశాం ({n}). మార్పులు లేవు."],
  verifyProblems: ["! Problems found ({n})", "! समस्याएँ मिलीं ({n})", "! సమస్యలు కనిపించాయి ({n})"],
  entry: ["Entry {n}", "रिकॉर्ड {n}", "రికార్డు {n}"],
  sealAltered: ["Sealed record was altered", "पुष्टि किए गए रिकॉर्ड में बदलाव हुआ", "నిర్ధారిత రికార్డు మారింది"],
  chainBroken: ["Chain is broken", "रिकॉर्ड की कड़ी टूटी है", "రికార్డుల గొలుసు తెగింది"],
  sealMismatch: ["Entry no longer matches its seal", "रिकॉर्ड अब पुष्टि से मेल नहीं खाता", "రికార్డు నిర్ధారణతో సరిపోలడం లేదు"],
  disputes: ["Disputes", "आपत्तियाँ", "అభ్యంతరాలు"],
  noDisputes: ["No disputes yet.", "अभी कोई आपत्ति नहीं है।", "ఇంకా అభ్యంతరాలు లేవు."],
  contractorSaid: ["Contractor said", "ठेकेदार ने कहा", "కాంట్రాక్టర్ చెప్పారు"],
  workerSaid: ["Worker said", "कामगार ने कहा", "కార్మికులు చెప్పారు"],
  afterFix: ["After correction", "सुधार के बाद", "సరిచేసిన తర్వాత"],
  escalate: ["Run escalation check", "लंबित आपत्तियाँ जाँचें", "పెండింగ్ అభ్యంతరాలను తనిఖీ చేయండి"],
  escalateNote: ["Disputes still open after {n} hours come to you.", "{n} घंटे में न सुलझी आपत्तियाँ आपके पास आती हैं।", "{n} గంటల తర్వాత కూడా పరిష్కారం కాని అభ్యంతరాలు మీకు వస్తాయి."],
  escalatedCount: ["Disputes escalated ({n}).", "आपके पास भेजी गई आपत्तियाँ ({n})।", "పంపిన అభ్యంతరాలు ({n})."],
  noEscalation: ["Nothing is overdue.", "कोई आपत्ति समय सीमा से आगे नहीं है।", "గడువు దాటిన అభ్యంతరాలు లేవు."],
  calling: ["Sayslip is calling", "सेस्लिप का कॉल", "సేస్లిప్ కాల్ చేస్తోంది"],
  answer: ["Answer", "कॉल उठाएँ", "కాల్ ఎత్తండి"],
  chooseCall: ["Choose your call language", "कॉल की भाषा चुनें", "కాల్ భాషను ఎంచుకోండి"],
  tapSpeak: ["Tap to speak", "बोलने के लिए दबाएँ", "మాట్లాడటానికి నొక్కండి"],
  demoReply: ["No microphone? Choose or type a reply.", "माइक नहीं है? जवाब चुनें या लिखें।", "మైక్ లేదా? జవాబును ఎంచుకోండి లేదా టైప్ చేయండి."],
  typeReply: ["Type your reply", "अपना जवाब लिखें", "మీ జవాబును టైప్ చేయండి"],
  sendReply: ["Send reply", "जवाब भेजें", "జవాబు పంపండి"],
  silenceReply: ["Stay silent", "चुप रहें", "మౌనంగా ఉండండి"],
  yes: ["yes", "हाँ", "అవును"],
  no: ["no", "नहीं", "కాదు"],
  balance: ["What is my balance?", "मेरा कितना बाकी है?", "నా బాకీ ఎంత?"],
  retryCall: ["Try again later", "बाद में फिर कोशिश करें", "తర్వాత మళ్లీ ప్రయత్నించండి"],
  closed: ["Call closed", "कॉल समाप्त", "కాల్ ముగిసింది"],
  backHome: ["Back to Sayslip", "सेस्लिप पर लौटें", "సేస్లిప్‌కు తిరిగి వెళ్లండి"],
  workerTitle: ["Your wage", "आपकी मज़दूरी", "మీ కూలీ"],
};

export const samples = {
  en: ["Lakshmi six hundred, advance one hundred. Ramesh seven hundred.", "Mary twelve hundred, paid five hundred."],
  hi: ["लक्ष्मी को छह सौ, एडवांस एक सौ। रमेश को सात सौ।", "इमरान को साढ़े सात सौ।"],
  te: ["లక్ష్మికి ఆరు వందలు, సరస్వతికి ఐదు వందల యాభై.", "లక్ష్మికి ఆరు వందలు, అడ్వాన్స్ వంద."],
};

let locale = "en";
try {
  // Storage can be unavailable on some private or embedded browser tabs.
  const saved = localStorage.getItem(storageKey);
  if (Object.hasOwn(languages, saved)) locale = saved;
} catch {}

export const getLanguage = () => locale;
export const displayName = (names, fallback = "") => names?.[locale] ?? fallback ?? "";
export const t = (key, values = {}, lang = locale) =>
  strings[key][languageIndex[lang]].replace(/\{(\w+)\}/g, (_, name) => values[name]);
export const count = (n) => Number(n).toLocaleString(languageCodes[locale]);
export const money = (n) => "₹" + count(n);
export const options = () => Object.entries(languages)
  .map(([lang, name]) => `<option value="${lang}" lang="${lang}">${name}</option>`).join("");

function applyLanguage() {
  document.documentElement.lang = locale;
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const attr of ["placeholder", "aria-label", "content"]) {
    for (const node of document.querySelectorAll(`[data-i18n-${attr}]`)) {
      node.setAttribute(attr, t(node.getAttribute(`data-i18n-${attr}`)));
    }
  }
  const menu = document.querySelector("#pageLanguage");
  menu.value = locale;
}

export function setLanguage(lang, { persist = true } = {}) {
  if (!Object.hasOwn(languages, lang)) return;
  locale = lang;
  if (persist) {
    try { localStorage.setItem(storageKey, lang); } catch {}
  }
  applyLanguage();
}

export function initLanguage({ onChange = () => {}, persist = true } = {}) {
  const menu = document.querySelector("#pageLanguage");
  menu.innerHTML = options();
  menu.addEventListener("change", () => {
    setLanguage(menu.value, { persist });
    onChange();
  });
  applyLanguage();
}

const apiMessages = [
  [/already has a wage line|more than one wage line/i, "duplicateLine"],
  [/Fix the flagged row/i, "fixFirst"],
  [/^(Name not recognised|Pick an existing worker|Enter a valid worker name)/i, "enterName"],
  [/^Choose a demo worker/i, "chooseDemoWorker"],
  [/^Check the amount for the advance/i, "checkAdjustment"],
  [/^Confirm the worker's name and wage/i, "confirmNameWage"],
  [/^Enter the worker's wage/i, "wageRequired"],
  [/^No wage heard/i, "noWage"],
  [/^More than one amount heard/i, "ambiguous"],
  [/^Advance, deduction and cash/i, "exceedsWage"],
  [/^Amounts cannot be negative/i, "negative"],
  [/^Amount is too large/i, "tooLarge"],
  [/^Enter whole rupees/i, "wholeRupees"],
  [/^This link is not valid/i, "invalidLink"],
  [/^This link has expired/i, "expiredLink"],
  [/^Nothing was heard/i, "silence"],
  [/^Type RESET to confirm/i, "resetCancelled"],
  [/^Audio processing is unavailable/i, "micError"],
  [/^That was too long/i, "tooLong"],
  [/^sealed record was altered/i, "sealAltered"],
  [/^chain is broken/i, "chainBroken"],
  [/^entry no longer matches its seal/i, "sealMismatch"],
];
export function message(value) {
  const unusual = /^₹(\d+) looks unusual/.exec(value);
  if (unusual) return t("unusual", { amount: money(unusual[1]) });
  const match = apiMessages.find(([pattern]) => pattern.test(value));
  return match ? t(match[1]) : t("requestFailed");
}
