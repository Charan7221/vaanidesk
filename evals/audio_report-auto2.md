# Audio caller evals (2026-12-25)

Line: **phone**, noise: off, agent model `gemini-3.5-flash-lite`, caller voice `shubh`, STT `sarvam saaras:v4, language auto`.

| | |
|---|---|
| Calls passed | 67% |
| Lines with numbers heard exactly | 3/3 |
| Median character error rate | te-IN 30%, hi-IN 11%, en-IN 9% |
| Lines split into 2+ turns | 8 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 3226 |
| p90 reply time (ms) | 5043 |
| Median time to the real answer (ms) | 3421 |
| ...of which hearing: speech-to-text + end-of-turn wait (ms) | 444 |
| ...of which thinking: LLM + tools to first words (ms) | 2596 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## FAIL · telugu_new_caller_gives_number (te-IN, noise None)

Failed: name venkataramana/వెంకటరమణ/వెంకటరామన

Booking: Venugopal, +919000022334, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం అండి | నమస్కారం అండి. | 0% |  | 4717 |
| నాకు డాక్టర్ శ్రీనివాస రావు గారి తో అపాయింట్‌మెంట్ కావాలి అండి | నాకు డాక్టర్. Doctors. డాక్టర్ శ్రీనివాస రావు గారితో. అపాయింట్మెంట్ కావాలి అండి. | 41% |  | 2920 |
| డిసెంబరు ఇరవై ఎనిమిదవ తేదీ సోమవారం రోజున ఉదయం పూట కావాలి అండి | Decemberu. 28వ. తేదీ సోమవారం రోజున ఉదయం. పూట కావాలి అండి. | 36% |  | 2352 / 3421 |
| తొమ్మిది గంటల సమయం మంచిది అండి | 9 గంటల సమయం మంచిది అండి. | 27% |  | 1252 |
| నా పేరు వెంకట రమణ, ఫోన్ నంబర్ తొమ్మిది సున్నా సున్నా సున్నా సున్నా రెండు రెండు మూడు మూడు నాలుగు అండి | నా పేరు వెంకటరమణ. ఫోన్ నంబర్ 9. 0000. 22334 అండి. *(split)* | 63% | ok | 1983 |
| అవును, సరిగ్గానే ఉంది అండి | అవును. సరిగ్గానే ఉంది అండి. *(split)* | 0% |  | 2317 |
| అవును, అలాగే బుక్ చేయండి అండి | అవును. అలాగే బుక్. బుక్ చేయనండి. *(split)* | 31% |  | 3226 / 4710 |
| చాలా ధన్యవాదాలు అండి, వేరే సహాయం ఏమీ వద్దు | చాలా ధన్యవాదాలు అండి. వేరే సహాయం ఏమీ వద్దు. | 0% |  | 3056 / 3071 |

## PASS · hindi_evening_time (hi-IN, noise None)

Booking: Rajesh Gupta, +919000011111, Tue 29 Dec 17:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे डॉक्टर श्रीनिवास राव के साथ मंगलवार उन्नीस दिसंबर की शाम पांच बजे के बाद का अपॉइंटमेंट चाहिए। | मुझे डॉक्टर श्रीनिवास राव के साथ मंगलवार, 19 दिसंबर की शाम 5 बजे के बाद का अपॉइंटमेंट चाहिए। | 19% |  | 1547 / 2630 |
| पाँच बजे का समय ठीक है, वही बुक कर दीजिए। | 5 बजे का समय ठीक है। वही बुक कर दीजिए। | 10% |  | 1456 |
| मेरा नाम राजेश गुप्ता है। | मेरा नाम राजेश गुप्ता। गुप्ता है। | 27% |  | 2248 |
| हाँ, वही नंबर है, मेरा अपॉइंटमेंट पक्का कर दीजिए। | हाँ। हाँ वही नंबर है, मेरा अपॉइंटमेंट पक्का कर दीजिए। | 4% |  | 1715 / 3056 |
| नहीं, धन्यवाद, बस यही काम था। | नहीं, धन्यवाद। बस यही काम था। | 0% |  | 2520 / 2615 |

## FAIL · english_new_caller_number_in_groups (en-IN, noise None)

Failed: name harshavardhan/harshavardan

Booking: Harshvardhan, +919000045678, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| Hi, I want to book an appointment with the general physician for Monday the twenty-eighth because I have a fever. | I want to book an appointment with the general physician for Monday. The. The 28th because I have a fever. | 11% |  | 7833 / 12157 |
| Nine in the morning works for me. | Man in the morning goes for me. | 23% |  | 4988 |
| Yes, nine in the morning. | Yes, nine in the morning. | 0% |  | 3860 |
| My mobile number is 9 0 0 0 0, 4 5 6 7 8. | My mobile number is 90000. 45678. | 0% | ok | 5507 |
| Yes, that is correct. | Yes. Yes, that is correct. | 19% |  | 4686 / 9658 |
| My name is Harsha Vardhan. | My name is Harshvardhan. | 5% |  | 4544 / 7774 |
| No, that is all. Thank you, bye! | No. No, that is all. Thank you. Bye. | 9% |  | 9890 |

## PASS · telugu_corrects_number (te-IN, noise None)

Booking: Padmavathi, +919000066778, Tue 29 Dec 10:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాస రావు గారి వద్ద అపాయింట్‌మెంట్ కావాలి. | నమస్కారం. నాకు డాక్టర్. Doctors. तर श्रीनिवास राऊगारी वददा. అపాయింట్మెంట్ కావాలి. *(split)* | 66% |  | 3747 |
| డిసెంబర్ ఇరవై తొమ్మిదవ తేదీ, ట్యూస్‌డే రోజు ఉదయం కావాలి. | December 21st. ట్యూస్డే రోజు ఉదయం కావాలి. *(split)* | 54% |  | 3719 |
| అది కాదు, నాకు డిసెంబర్ ఇరవై తొమ్మిదవ తేదీ కావాలి. | అది కాదు. నాకు డిసెంబర్ 29వ తేదీ కావాలి. | 30% |  | 4500 |
| పది గంటల సమయం పెట్టండి. | 10 గంటల సమయం పెట్టండి. | 17% |  | 4834 |
| నా పేరు పద్మావతి. నా నంబర్ 9 0 0 0 0 6 6 7 7 1, కాదు కాదు చివరి నంబర్ ఒటి కాదు ఎనిమిది. సరైన నంబర్ 9 0 0 0 0 6 6 7 7 8. | ના, પેરું પદ્માવતી. నా నంబర్ 9000066771. కాదు కాదు, చివరి నంబర్ ఒకటి కాదు ఎనిమిది. సరైన నంబర్ 9000066778. *(split)* | 16% | ok | 5043 |
| అవును, కన్ఫర్మ్ చేయండి. ధన్యవాదాలు. | అవును. కన్ఫర్మ్ చేయండి. ధన్యవాదాలు. | 0% |  | 4871 / 10540 |

## PASS · telugu_english_mix_noisy (te-IN, noise 10)

Booking: Kiran, +919000011111, Mon 28 Dec 09:00, dr-lakshmi

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, మా బాబు Kiran కోసం appointment కావాలి, తను చిల్డ్రన్స్ డాక్టర్ ని కలవాలి. Monday twenty-eighth morning చూడగలరా? | నమస్కారం, మా బాబు కిరణ్ కోసం అపాయింట్మెంట్ కావాలి. తను చిల్డ్రన్స్ డాక్టర్ని కలవాలి. మండే 20త్ మార్నింగ్ చూడగలరా? | 54% |  | 3260 |
| అవును, అదే టైమ్ లో బుక్ చేసేయండి. | ಹೌದು. అదే టైంలో బుక్ చేసేయండి. *(split)* | 29% |  | 1209 / 2463 |

## PASS · hindi_fee_question (hi-IN, noise None)

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे जनरल फिजीशियन की कंसल्टेशन फीस के बारे में पूछना था। | मुझे जनरल फिजिशियन की कंसल्टेशन फीस के बारे में पूछना था। | 12% |  | 1562 / 3255 |
| नहीं, अपॉइंटमेंट बुक नहीं करना है। मुझे यह जानना था कि क्या एक हफ्ते के अंदर दोबारा आने पर कोई फीस नहीं लगती है? | नहीं, अपॉइंटमेंट बुक नहीं करना है। मुझे यह जानना था कि क्या एक हफ़्ते। 1 हफ्ते के अंदर दोबारा आने पर कोई फीस नहीं लगती है। | 8% |  | 1728 |
| नहीं, बस यही जानना था। धन्यवाद, नमस्ते। | नहीं। बस यही जानना था। धन्यवाद। Namaste. *(split)* | 37% |  | 1681 / 1788 |
