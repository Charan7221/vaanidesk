# Audio caller evals (2026-12-25)

Line: **phone**, noise: off, agent model `gemini-3.5-flash-lite`, caller voice `shubh`, STT `sarvam saaras:v4, language call`.

| | |
|---|---|
| Calls passed | 67% |
| Lines with numbers heard exactly | 3/4 |
| Median character error rate | te-IN 19%, hi-IN 13%, en-IN 2% |
| Lines split into 2+ turns | 5 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 1592 |
| p90 reply time (ms) | 2978 |
| Median time to the real answer (ms) | 2372 |
| ...of which hearing: speech-to-text + end-of-turn wait (ms) | 458 |
| ...of which thinking: LLM + tools to first words (ms) | 1124 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## PASS · telugu_new_caller_gives_number (te-IN, noise None)

Booking: వెంకటరమణ, +919000022334, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాస రావు గారి దగ్గర అపాయింట్‌మెంట్ కావాలి. | నాకు డాక్టర్. డాక్టర్ శ్రీనివాస రావు గారి దగ్గర అపాయింట్మెంట్ కావాలి. | 15% |  | 1571 |
| డిసెంబర్ ఇరవై ఎనిమిదవ తేదీ సోమవారం ఉదయం కావాలి. | డిసెంబర్ 28వ తేదీ సోమవారం ఉదయం కావాలి. | 29% |  | 2035 / 3297 |
| ఉదయం తొమ్మిది గంటలకు పెట్టండి. | ఉదయం 9 గంటలకు పెట్టండి. | 27% |  | 1642 |
| తొమ్మిది సున్నా సున్నా సున్నా సున్నా రెండు రెండు మూడు మూడు నాలుగు | 9000. 00. 00. 22334. | 100% | ✗ 0000022334 | 1417 |
| కాదు, తొమ్మిది సున్నా సున్నా సున్నా సున్నా రెండు రెండు మూడు మూడు నాలుగు. | కాదు. 9000022334. *(split)* | 93% | ok | 2111 |
| అవును, సరిగ్గా అదే. | అవును. సరిగ్గా అదే. | 0% |  | 1558 |
| నా పేరు వెంకట రమణ. | నా పేరు వెంకటరమణ. | 0% |  | 1594 |
| అవును, అలాగే చేయండి. | అవును. అలాగే చేయండి. | 0% |  | 1517 / 2711 |
| చాలా ధన్యవాదాలు, వేరే సహాయం ఏమీ వద్దు. నమస్కారం. | చాలా ధన్యవాదాలు. వేరే సహాయం ఏమీ వద్దు. నమస్కారం. *(split)* | 0% |  | 2144 / 2146 |

## FAIL · hindi_evening_time (hi-IN, noise None)

Failed: booking after 17:00

Booking: राजेश गुप्ता, +919000011111, Tue 29 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| मुझे डॉक्टर श्रीनिवास राव के साथ मंगलवार उनसठ दिसंबर को शाम पाँच बजे के बाद का अपॉइंटमेंट चाहिए। | मुझे डॉक्टर। डॉक्टर। डॉक्टर श्रीनिवास राव के साथ मंगलवार 59 दिसंबर को शाम 5 बजे के बाद का अपॉइंटमेंट चाहिए। | 29% |  | 2085 |
| अच्छा, तो मंगलवार उनतीस दिसंबर को सुबह ही कोई समय दे दीजिए। | अच्छा। तो मंगलवार 29 दिसंबर को सुबह ही कोई समय दे दीजिए। | 13% |  | 1569 / 2672 |
| सुबह नौ बजे का ठीक है। मेरा नाम राजेश गुप्ता है। | सुबह 9 बजे का ठीक है। मेरा नाम राजेश डुग्गल है। गुप्ता है। | 29% |  | 1550 |
| हाँ, राजेश गुप्ता ठीक है। धन्यवाद। | हाँ, राजेश गुप्ता ठीक है। धन्यवाद। | 0% |  | 1527 / 2694 |
| नहीं, बस इतना ही, शुक्रिया। | नहीं, बस। बस, एट प्लेन। शुक्रिया। *(split)* | 58% |  | 2798 |

## PASS · english_new_caller_number_in_groups (en-IN, noise None)

Booking: Harshvardhan, +919000045678, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| Hi, I want to book an appointment with the general physician for Monday the twenty-eighth of December. I've been having a fever. | I want to book an appointment with a general physician for Monday the 28th of December. I have been having a fever. *(split)* | 17% |  | 6240 / 16127 |
| Nine in the morning is fine. | 9 in the morning is fine. | 18% |  | 5793 |
| My name is Harsha Vardhan. | My name is. Harshvardhan. | 5% |  | 4530 |
| 9 0 0 0 0, 4 5 6 7 8 | 90000. 45678 | 0% | ok | 9659 |
| Yes, that is correct. | Yes, that is correct. | 0% |  | 2978 |
| Yes, please go ahead. | Yes. Please go ahead. | 0% |  | 1307 / 2598 |

## FAIL · telugu_corrects_number (te-IN, noise None)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-rao; phone +919000066778; name padmavathi/padmavati/పద్మావతి

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నేను Dr. Srinivasa Rao గారి దగ్గర appointment బుక్ చేసుకోవాలి. | నమస్కారం. నేను డాక్టర్ శ్రీనివాసరావు గారి దగ్గర. అపాయింట్మెంట్ బుక్ చేసుకోవాలి. | 56% |  | 1486 |
| డిసెంబర్ ఇరవై తొమ్మిదవ తారీఖున, ట్యూస్డే మార్నింగ్ కావాలి. | డిసెంబర్ 29వ తారీఖున. ట్యూస్డే మార్నింగ్ కావాలి. | 26% |  | 1412 / 3046 |
| మొదటి సమయమే బుక్ చేయండి. | మొదటి సమయం బుక్. బుక్ చేయండి. | 17% |  | 1161 |
| 9 0 0 0 0 6 6 7 7 1. అయ్యా, చివరి నంబరు ఒకటి కాదు, ఎనిమిది. సరైన నంబరు 9 0 0 0 0 6 6 7 7 8. | 9000016771. అయ్యా. చివరి నంబర్ 1 కాదు. 8. సరే, నంబర్ 900006. 6778. *(split)* | 20% | ok | 1591 |
| అవును, సరిగ్గా అదే నంబరు. | అవును. సరగ అదే నంబరు. | 8% |  | 2759 |
| నా పేరు పద్మావతి. | నా పేరు పద్మావతి. | 0% |  | 1552 |

## PASS · telugu_english_mix_noisy (te-IN, noise 10)

Booking: కిరణ्, +919000011111, Mon 28 Dec 09:00, dr-lakshmi

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, మా బాబు కిరణ్ కోసం appointment కావాలి. Children's doctor దగ్గర Monday twenty-eighth morning చూడాలి, కొంచెం రోడ్డు మీద ఉన్నాను ట్రాఫిక్ లో. | నమస్కారం. మా బాబు కిరణ్ కోసం అపాయింట్మెంట్ కావాలి. చిల్డ్రన్స్ డాక్టర్ దగ్గర మండే 28 మంత్ చూడాలి. కొంచెం రోడ్డు మీద ఉన్నాను, ట్రాఫిక్ లో. | 57% |  | 1881 / 3110 |
| తొమ్మిది గంటలకే బుక్ చేయండి, అదే మంచిది. | 9 గంటలకే బుక్ చేయండి. అదే మంచిది. | 22% |  | 1255 |
| అవును, అదే కన్ఫర్మ్ చేయండి. ధన్యవాదాలు. | అదే కన్ఫర్మ్ చేయండి. ధన్యవాదాలు. | 16% |  | 1642 / 3031 |

## PASS · hindi_fee_question (hi-IN, noise None)

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे जनरल फिजिशियन की कंसल्टेशन फीस के बारे में पूछना था। | मुझे जनरल फिजिशियन की कंसल्टेशन फीस के बारे में पूछना था। | 12% |  | 1316 / 2719 |
| मुझे अपॉइंटमेंट बुक नहीं करना है। क्या एक हफ्ते के भीतर अगला विजिट फ्री होता है? | मुझे अपॉइंटमेंट बुक नहीं करना है। क्या 1 हफ्ते के भीतर अगला विजिट फ्री होता है? | 5% |  | 2022 |
| नहीं, शुक्रिया, मुझे बस यही जानना था। | नहीं, शुक्रिया। मुझे बस यही जानना था। | 0% |  | 1374 / 1466 |
