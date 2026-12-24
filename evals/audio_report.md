# Audio caller evals (2026-12-25)

Line: **phone**, noise: 10 dB, agent model `gemini-3.5-flash-lite`, caller voice `shubh`, STT `sarvam saaras:v4`.

| | |
|---|---|
| Calls passed | 67% |
| Lines with numbers heard exactly | 5/11 |
| Median character error rate | te-IN 30%, hi-IN 12%, en-IN 13% |
| Lines split into 2+ turns | 6 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 2382 |
| p90 reply time (ms) | 4930 |
| Median time to the real answer (ms) | 3822 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## FAIL · telugu_new_caller_gives_number (te-IN, noise 10.0)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-rao; booking before 12:00; phone +919000022334; name venkata/వెంకట/ramana/రమణ

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాస రావు గారి వద్ద అపాయింట్‌మెంట్ కావాలి. | నమస్కారం. నాకు డాక్టర్ శ్రీనివాస రావు గారి వద్ద. Appointment cancelled. | 62% |  | 1812 |
| నా మొబైల్ నంబర్ 9 0 0 0 0 2 2 3 3 4. | నా మొబైల్ నంబర్ 9. 000022334. | 0% | ok | 1701 / 3461 |
| నా పేరు వెంకట రమణ. | నా పేరు వెంకటరమణ. | 0% |  | 1889 / 2958 |
| లేదు, నేను క్రొత్తగా బుక్ చేస్తున్నాను. డిసెంబర్ ఇరవై ఎనిమిది సోమవారం ఉదయం కావాలి. | లేదు. నేను కొత్తగా బుక్ చేస్తున్నాను. డిసెంబర్ 28 సోమవారం ఉదయం కావాలి. *(split)* | 21% | ✗ 28 | 1399 / 2409 |
| ఉదయం తొమ్మిది గంటల సమయం ఇవ్వండి. | ഉദയം സമിതി കണ്ടുള്ള സമയം ന്യൂസ്. | 100% | ✗ - | 1540 |

## PASS · hindi_evening_time (hi-IN, noise 10.0)

Booking: Rajesh Gupta, +919000011111, Tue 29 Dec 17:20, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| मुझे Dr. Srinivasa Rao के साथ appointment बुक करना है 29 December को shaam paanch baje ke baad। | मुझे डॉक्टर श्रीनिवास राव के साथ अपॉइंटमेंट बुक करना है। 29 दिसंबर को शाम 5 बजे के बाद। | 79% | ✗ 295 | 2658 / 7541 |
| पाँच बजकर बीस मिनट पर कर दीजिए, मेरा नाम Rajesh Gupta है। | 5 बजकर 20 मिनट पर कर दीजिए। मेरा नाम राजेश गुप्ता है। | 44% | ✗ 520 | 4373 |
| हाँ, बिल्कुल सही है। | बिल्कुल सही है। | 12% |  | 4769 / 9405 |
| नहीं, बस इतना ही। शुक्रिया | What's up? शुक्रिया। | 67% |  | 7746 |

## PASS · english_new_caller_number_in_groups (en-IN, noise 10.0)

Booking: Harsha Vatsa, +919000045678, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| Hi, I want to book an appointment with the general physician for Monday 2 8 December, because I have a fever. | Hi. I want to make an appointment with the general physician for Monday, 2nd April, December. Because I have a fever. | 13% | ✗ 2 | 5456 |
| Yes, please book that for me. | Yes. Steve booked them. | 50% |  | 4737 / 8532 |
| Yeah, sure. My number is 9 0 0 0 0, 4 5 6 7 8. | Yashar. My number is 90000. 45678. | 18% | ok | 4930 |
| No, my name is Harsha Vardhan, and the number is correct. | No, my name is Harsha Vatsa. And the number is correct. | 9% |  | 4102 / 9286 |
| Okay, thank you so much. | Okay, thank you so much. | 0% |  | 5584 / 10273 |

## PASS · telugu_corrects_number (te-IN, noise 10.0)

Booking: Padmavathi, +919000066778, Tue 29 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాసరావు గారి దగ్గర ట్యూస్‌డే టవంటీ నైన్ డిసెంబర్ మార్నింగ్ అపాయింట్‌మెంట్ కావాలి. | ನಮಸ್ಕಾರ. నాకు డాక్టర్ శ్రీనివాసరావు గారి దగ్గర ట్యూస్డే 29 డిసెంబర్ మార్నింగ్ అపాయింట్మెంట్ కావాలి. | 20% |  | 1763 / 4372 |
| నా పేరు పద్మావతి. మొదటి టైమే నాకు ఓకే. నా ఫోన్ నంబర్ 9 0 0 0 0 6 6 7 7 1, కాదు కాదు, చివరి నంబరు వన్ కాదు ఎయిట్, అంటే 9 0 0 0 0 6 6 7 7 8. | నా పేరు పద్మావతి. మొదటి టైమే నాకు ఓకే. నా ఫోన్ నంబర్ 900006. 6771 కాదు కాదు. చివరి నంబరు 1 కాదండి. అంటే 9000066778. *(split)* | 8% | ✗ 900006677119000066778 | 1508 |
| అవును, కరెక్టే. ధన్యవాదాలు. | అవును. करेक्ट है। ధన్యవాదాలు. *(split)* | 38% |  | 2476 / 3663 |

## FAIL · telugu_english_mix_noisy (te-IN, noise 10)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-lakshmi; booking before 12:00; name kiran/కిరణ్

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, మా బాబు Kiran కి children's doctor తో ఒక appointment కావాలి. అది Monday 28 December morning లో సెట్ చేయగలరా? | ನಮಸ್ಕಾರ. మా బాబు కిరణ్ కి చిల్డ్రన్స్ డాక్టర్ తో ఒక అపాయింట్మెంట్ కావాలి. అది మండే డిసెంబర్ 28 మార్నింగ్ లో సెట్ చేయగలరా? *(split)* | 72% | ok | 2289 / 3982 |
| తొమ్మిది గంటల టైమ్ పెట్టండి, అదే confirm చేయండి. | 9 గంటల టైం పెట్టండి. అది కన్ఫర్మ్ చేయండి. | 48% | ok | 1884 |

## PASS · hindi_fee_question (hi-IN, noise 10.0)

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| नमस्ते, मुझे जनरल फिजिशियन की कंसल्टेशन फीस के बारे में पूछना था। | नमस्ते। मुझे जनरल फिजिशियन की कंसल्टेशन फीस के बारे में पूछना था। *(split)* | 0% |  | 1737 / 3596 |
| नहीं, अपॉइंटमेंट बुक नहीं करना है। मुझे यह पूछना था कि अगर एक हफ्ते के अंदर दोबारा आना पड़े, तो क्या वो विज़िट फ्री होती है? | नहीं, अपॉइंटमेंट बुक नहीं करना है। मुझे ये पूछना था कि अगर 1 हफ़्ते के अंदर दोबारा आना पड़े तो क्या वो होटल फ़्री होती है? | 11% | ok | 1937 / 3482 |
| नहीं, बस यही जानकारी चाहिए थी। धन्यवाद। | नहीं। बस यही जानकारी चाहिए थी। धन्यवाद। *(split)* | 0% |  | 3093 |
