# Audio caller evals (2026-12-25)

Line: **phone**, noise: off, agent `cerebras gpt-oss-120b`, caller `cerebras gpt-oss-120b`, caller voice `shubh`, STT `sarvam saaras:v4, language call`.

| | |
|---|---|
| Calls passed | 60% |
| Lines with numbers heard exactly | 4/4 |
| Median character error rate | te-IN 3%, hi-IN 14%, en-IN 11% |
| Lines split into 2+ turns | 5 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 1208 |
| p90 reply time (ms) | 52029 |
| Median time to the real answer (ms) | 1738 |
| ...of which hearing: speech-to-text + end-of-turn wait (ms) | 506 |
| ...of which thinking: LLM + tools to first words (ms) | 690 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## PASS · telugu_new_caller_gives_number (te-IN, noise None)

Booking: వెంకటరమణ, +919000022334, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| డాక్టర్ శ్రీనివాస రావు గారిని సోమవారం 28 డిసెంబర్ ఉదయం అపాయింట్మెంట్ చేసుకోవాలనుకుంటున్నాను. నా పేరు వెంకట రమణ. దయచేసి బుక్ చేయండి. | డాక్టర్ శ్రీనివాస రావు గారిని సోమవారం. 28 డిసెంబర్ ఉదయం అపాయింట్మెంట్. చేసుకోవాలనుకుంటున్నాను. నా పేరు వెంకటరమణ. దయచేసి బుక్ చేయండి. బుక్ చేయండి. | 9% |  | 1130 / 1736 |
| 9 0 0 0 0 2 2 3 3 4 | 9000022334. | 0% | ok | 1207 / 1740 |
| అవును, బుక్ చేయండి. | అవును. బుక్. బుక్ చేయండి. | 27% |  | 1292 / 1861 |
| ధన్యవాదాలు, నమస్తే. | ధన్యవాదాలు. నమస్తే. | 0% |  | 1228 |

## FAIL · telugu_new_caller_gives_number (te-IN, noise None)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-rao; booking before 12:00; phone +919000022334; name venkataramana/వెంకటరమణ/వెంకటరామన

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| డాక్టర్ శ్రీనివాసరావ్ గారిని సోమవారం రెండవ తేదీ ఉదయం బుక్ చేయగలరా? | డాక్టర్ శ్రీనివాసరావు గారిని సోమవారం 2వ తేదీ ఉదయం బుక్ చేయగలరా? | 9% |  | 54689 / 55310 |
| నా పేరు వేంకట రమణ. మొబైల్ నంబర్ 9 0 0 0 0 2 2 3 3 4. | నా పేరు వెంకటరమణ. మొబైల్ నంబర్ 900. 0022334. | 3% | ok | 1811 |
| అవును, బాగుంది. ధన్యవాదాలు. | అవును. బాగుంది. ధన్యవాదాలు. | 0% |  | 56047 |

## FAIL · hindi_evening_time (hi-IN, noise None)

Failed: outcome=booked; 1 active booking(s); booking day; booking with dr-rao; booking after 17:00; name rajeshgupta/राजेशगुप्ता

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| डॉ. श्रीनिवास राव की अपॉइंटमेंट श्याम पांच बजे के बाद बुक कर दें। मेरा नाम राजेश गुप्ता है। | डॉक्टर श्रीनिवास राव की अपॉइंटमेंट शाम 5 बजे के बाद बुक कर दें। मेरा नाम राजेश गुप्ता है। *(split)* | 14% |  | 1072 |
| मंगलवार २९ दिसंबर को शाम पाँच बजे के बाद। | मंगलवार 29 दिसंबर को शाम 5 बजे के बाद। | 19% |  | 1107 / 57608 |
| पाँच बजे ठीक रहेगा। | 5 बजे ठीक रहेगा। | 27% |  | 986 |
| धन्यवाद, नमस्ते। | धन्यवाद। नमस्ते। | 0% |  | 52029 |

## PASS · hindi_evening_time (hi-IN, noise None)

Booking: राजेश गुप्ता, +919848022334, Tue 29 Dec 17:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| डॉ. श्रीनिवास राव का टर्मिन बुक करना है, मंगलवार २९ दिसंबर को शाम पाँच बजे के बाद। | डॉक्टर श्रीनिवास राव का टर्मिन बुक करें। बुक करना है। मंगलवार 29 दिसंबर को शाम 5 बजे के बाद। | 27% |  | 1086 / 1438 |
| नाम राजेश गुप्ता है, मोबाइल 9 8 4 8 0 2 2 3 3 4। | नाम राजेश गुप्ता। गुप्ता है। मोबाइल 9848022334। *(split)* | 19% | ok | 1054 |
| पूरा नाम राजेश गुप्ता है। | पूरा नाम राजेश गुप्ता है। | 0% |  | 1060 / 1599 |
| हां, ठीक है, पुष्टि कर दें। | हाँ। ठीक है। पुष्टि कर दे। *(split)* | 10% |  | 51656 / 52216 |
| धन्यवाद, अलविदा। | धन्यवाद। अलविदा। *(split)* | 0% |  | 1025 |

## PASS · english_new_caller_number_in_groups (en-IN, noise None)

Booking: Harsha Vardhan, +919000045678, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| Hi Vaani, I need to book an appointment with the general physician for Monday the twenty‑eighth, I have a fever. My name is Harsha Vardhan and my mobile is nine zero zero zero zero, four five six seven eight. | Hi Vani. I need to book an appointment with the general physician for Monday the 28th. I have a fever. My name is Harsha Vardhan. And my mobile is 9000045678 *(split)* | 32% | ok | 50418 / 50924 |
| Yes, that's perfect. Please book it. | Yes, that's perfect. Please book it. | 0% |  | 1210 / 1702 |
| Thanks, Vaani. Bye. | Thanks, Vani. My. | 21% |  | 1981 |
| Bye. | Bye. | 0% |  | 1059 |
