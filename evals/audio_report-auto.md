# Audio caller evals (2026-12-25)

Line: **phone**, noise: off, agent model `gemini-3.5-flash-lite`, caller voice `shubh`, STT `sarvam saaras:v4, language auto`.

| | |
|---|---|
| Calls passed | 83% |
| Lines with numbers heard exactly | 3/3 |
| Median character error rate | te-IN 22%, hi-IN 4%, en-IN 0% |
| Lines split into 2+ turns | 11 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 2534 |
| p90 reply time (ms) | 4968 |
| Median time to the real answer (ms) | 4235 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## PASS · telugu_new_caller_gives_number (te-IN, noise None)

Booking: Venkataramana, +919000022334, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాస రావు గారి దగ్గర అపాయింట్మెంట్ కావాలి. | నమస్కారం. నాకు డాక్టర్ శ్రీనివాస రావు గారి దగ్గర. అపాయింట్మెంట్ కావాలి. | 0% |  | 1828 |
| సోమవారం ఇరవై ఎనిమిదవ తారీకు ఉదయం కావాలి. | సోమవారం 28వ తారీఖు ఉదయం కావాలి. | 38% |  | 2534 / 3728 |
| తొమ్మిది గంటల సమయమే పెట్టండి. | 9 గంటల సమయమే పెట్టండి. | 27% |  | 1890 |
| సరే, తొమ్మిది సున్నా సున్నా సున్నా సున్నా రెండు రెండు మూడు మూడు నాలుగు. | సరే. 9000022334. | 93% | ok | 1678 |
| నా పేరు వెంకట రమణ. | నా పేరు వెంకటరమణ. | 0% |  | 1938 |
| అవును, ఖచ్చితంగా బుక్ చేయండి. | అవును. ఖచ్చితంగా బుక్ చేయండి. *(split)* | 0% |  | 2373 / 5960 |

## FAIL · hindi_evening_time (hi-IN, noise None)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-rao; booking after 17:00; name rajeshgupta/राजेशगुप्ता

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे डॉक्टर Srinivasa Rao से appointment चाहिए। मंगलवार उनसठ दिसंबर को shaam paanch baje ke baad का समय चाहिए। | मुझे डॉक्टर श्रीनिवास राव से अपॉइंटमेंट चाहिए। मंगलवार 59 दिसंबर को शाम 5 बजे के बाद का समय चाहिए। *(split)* | 66% |  | 4968 |
| शाम को जो भी पहला समय मिल जाए, वह ठीक है। | शाम को जो भी पहला समय मिल जाए। वह ठीक है। | 0% |  | 3816 / 6089 |
| हाँ, बिल्कुल बुक कर दीजिए। | हाँ, बिल्कुल बुक कर दीजिए। | 0% |  | 2479 / 5143 |

## PASS · english_new_caller_number_in_groups (en-IN, noise None)

Booking: Harshavardhan, +919000045678, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| Hi, I want to book the general physician for Monday the twenty-eighth, please, because I have a fever. | Hi, I want to book. Book the general physician for Monday the 28th. 8 please. Because I have a fever. | 18% |  | 2552 / 5065 |
| Nine in the morning is fine. | 9 in the morning is. Is fine. | 27% |  | 2255 |
| My number is 9 0 0 0 0, 4 5 6 7 8. | My number is 90000. 45678. *(split)* | 0% | ok | 3152 |
| Yes, that is correct. | Yes. Yes, that is. That is correct. | 56% |  | 2997 |
| My name is Harsha Vardhan. | My name is Harshavardhan. | 0% |  | 2323 |
| Yes, please book it. | Yes. Please book it. *(split)* | 0% |  | 1991 / 4361 |
| Thank you, bye. | Thank you. Bye. | 0% |  | 2400 |

## PASS · telugu_corrects_number (te-IN, noise None)

Booking: Padmavathi, +919000066778, Tue 29 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నేను డాక్టర్ శ్రీనివాసరావు గారిని డిసెంబర్ ఇరవై తొమ్మిదవ తేదీ మంగళవారం ఉదయం కలవడానికి అపాయింట్‌మెంట్ బుక్ చేసుకోవాలి. | నమస్కారం. నేను డాక్టర్ శ్రీనివాసరావు గారిని. డిసెంబర్ 29వ తేదీ మంగళవారం ఉదయం కలవడానికి. Appointment book. బుక్ చేసుకోవాలి. | 36% |  | 4163 / 8697 |
| తొమ్మిది గంటల సమయం ఇవ్వండి, నా నంబర్ 9 0 0 0 0 6 6 7 7 1, అయ్యో కాదు చివరి నంబర్ ఒకటి కాదు ఎనిమిది, సరియైన నంబర్ 9 0 0 0 0 6 6 7 7 8. | 9 గంటల సమయం ఇవ్వండి. ના નંબર. 9000. 066771. అయ్యో కాదు. చివరి నంబర్ 1 కాదు 8. సరియైన నంబర్ 900. 0066778. *(split)* | 23% | ok | 5228 |
| అవును, నా పేరు పద్మావతి. | అవును. నా పేరు పద్మావతి. | 0% |  | 5464 |
| అవును, కచ్చితంగా బుక్ చేయండి. | అవును, ఖచ్చితంగా బుక్ చేయండి. | 8% |  | 4401 / 9131 |
| లేదు, చాలు. ధన్యవాదాలు, ఉంటాను. | లేదు. चालू। ధన్యవాదాలు. ఉంటాను. *(split)* | 15% |  | 7912 / 13915 |

## PASS · telugu_english_mix_noisy (te-IN, noise 10)

Booking: Kiran, +919000011111, Mon 28 Dec 09:00, dr-lakshmi

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్తే, నా కొడుకు కిరణ్ కోసం children's doctor దగ్గర Monday twenty eighth morning ఒక appointment కావాలి. రోడ్డు మీద ఉన్నాను, కొంచెం noise ఉంది. | Namaste. Give. ఒక కిరణ్ కోసం చిల్డ్రన్స్ డాక్టర్ పెంచడం అంటే. 28 మార్నింగ్ అపాయింట్మెంట్ కావాలి, రోడ్డు మీద ఉన్నాను, కొంచెం నాయిస్. *(split)* | 81% |  | 2711 / 4235 |
| హా కుదురుతుంది, అదే confirm చేయండి. | Haakudu. అదే కన్ఫర్మ్ చేయండి. *(split)* | 78% |  | 4299 / 7417 |
| చాలు, చాలా ధన్యవాదాలు. | चालू। చాలా ధన్యవాదాలు. *(split)* | 20% |  | 3455 / 5744 |

## PASS · hindi_fee_question (hi-IN, noise None)

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे जनरल फिजीशियन की कंसल्टेशन फी जाननी है। | मुझे जनरल फिजिशियन की कंसल्टेशन फ़ी जाननी है। | 15% |  | 1657 / 3287 |
| जी, क्या एक हफ्ते के अंदर दोबारा आने पर कोई फीस नहीं लगती है? | जी। क्या 1 हफ्ते के अंदर दोबारा आने पर कोई फीस नहीं लगती है? *(split)* | 7% |  | 2252 |
| नहीं, मुझे अभी अपॉइंटमेंट बुक नहीं करना है, सिर्फ जानकारी चाहिए थी। धन्यवाद। | नहीं। मुझे अभी अपॉइंटमेंट बुक नहीं करना है। सिर्फ जानकारी चाहिए थी। धन्यवाद। *(split)* | 0% |  | 1732 / 3009 |
