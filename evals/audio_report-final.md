# Audio caller evals (2026-12-25)

Line: **phone**, noise: off, agent model `gemini-3.5-flash-lite`, caller voice `shubh`, STT `sarvam saaras:v4, language call`.

| | |
|---|---|
| Calls passed | 0% |
| Lines with numbers heard exactly | 1/1 |
| Median character error rate | te-IN 18% |
| Lines split into 2+ turns | 1 |
| Lines the agent didn't answer | 0 |
| Median reply time (ms) | 1616 |
| p90 reply time (ms) | 1764 |
| Median time to the real answer (ms) | 2191 |
| ...of which hearing: speech-to-text + end-of-turn wait (ms) | 492 |
| ...of which thinking: LLM + tools to first words (ms) | 1072 |

Reply time = caller stopped talking -> agent's first words (text; add --agent-voice for audio), which may be a filler like "one moment". Answer time = the first words after the last tool call.

## FAIL · telugu_new_caller_gives_number (te-IN, noise None)

Failed: name venkataramana/వెంకటరమణ/వెంకటరామన

Booking: వెంకటరామ, +919000022334, Mon 28 Dec 09:00, dr-rao

| Caller said | Agent heard | CER | Numbers | Reply / answer ms |
|---|---|---|---|---|
| నమస్కారం, నాకు డాక్టర్ శ్రీనివాస రావు గారి దగ్గర అపాయింట్మెంట్ కావాలి. మోకాళ్ళ నొప్పుల కోసం. | నాకు డాక్టర్ శ్రీనివాసరావు గారి దగ్గర అపాయింట్మెంట్ కావాలి. మోకాళ్ళ నొప్పుల కోసం. *(split)* | 12% |  | 2221 / 3283 |
| అవును, డిసెంబర్ ఇరవై ఎనిమిదవ తేదీ సోమవారం ఉదయం పూట కావాలి. | అవును. డిసెంబర్ 28వ తేదీ సోమవారం ఉదయం పూట కావాలి. | 24% |  | 1635 / 2835 |
| ఉదయం తొమ్మిది గంటలకు పెట్టండి. | ఉదయం 9 గంటలకు పెట్టండి. | 27% |  | 1399 |
| నా పేరు వెంకట రమణ, మొబైల్ నంబర్ తొమ్మిది సున్నా సున్నా సున్నా సున్నా రెండు రెండు మూడు మూడు నాలుగు. | నా పేరు వెంకటరామ. మొబైల్ నంబర్ 9000022334. | 67% | ok | 1498 |
| అవును, బుక్ చేయండి. | అవును. బుక్ చేయండి. | 0% |  | 1596 / 2601 |
| సరేనండి, ధన్యవాదాలు. | సరేనండి. ధన్యవాదాలు. | 0% |  | 1764 / 1781 |
