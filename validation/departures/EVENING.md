# Checking the 43 remaining line 5 questions

The [earlier replay](retest.json) left 43 line 5 questions unanswered. A separate [schedule check](evening.py) found **39 earlier boarding minutes missing on 1 January 2027**. Four questions about the [disputed 22:25 journey](READINGS.md#the-2225-on-1-january-requires-operator-clarification) stay unanswered. This check compares service-day minutes on one line. It cannot establish a cancellation, select an alternative or issue advice. Several questions concern the same journey.

| From | To | Missing minutes |
| --- | --- | ---: |
| Skillingenäs | Roslundavägen | 6 |
| Nättraby hörnet | Bergåsa station | 2 |
| Bergåsa station | Nättraby hörnet | 9 |
| NKT Arena Karlskrona | Karlskrona centrum | 4 |
| Karlskrona centrum | NKT Arena Karlskrona | 3 |
| Bergåsa station | Varvet | 6 |
| Varvet | Bergåsa station | 9 |

## Evidence

The [12 and 14 December releases](README.md#how-to-reproduce-the-evidence) each supply both service dates. Each has 130 trips and 2,894 calls for Friday 18 December and 32 trips and 731 calls for Friday 1 January. This includes the Karlshamn service sharing the line number. The check compares all ordered call sequences with their multiplicities across editions. It rejects incomplete files, different stop identities, estimates, unexpected access restrictions and inconsistent clocks. Both releases can share a source.

Each of the 39 earlier minutes has a direct trip serving both stops in order. The boarding and arrival times match the original printed column. The check does not read the later print labels to decide the outcome. It requires the complete later schedules to contain **no call at the boarding stop at that minute**, including a dwell or a terminal call. A split journey still needs a first boarding. Both later inventories omit Skillingenäs and Varvet entirely.

- For three questions, a duplicated trip from Färmanstorpsv at 07:17 has identical travel segments. They are the 07:18 from Skillingenäs, 07:30 from Nättraby hörnet and 07:41 from Bergåsa station.
- For four departures at NKT Arena between 14:14 and 15:14, a bus starts there as another passes through. They have identical departure minutes and onward calls to Karlskrona centrum. Both allow boarding. The through journey also allows alighting at NKT.
- At Bergåsa station at 07:03 one trip serves Varvet at 07:14. A second terminates at Karlskrona centrum at 07:11 without a simultaneous onward line 5 departure. Only the Varvet trip supports the original question.

The [tests](evening_test.py) check reversed rows, altered identities, times and access, missing and additional calls, contradictory duplicates and a potential onward connection. Run `python -X utf8 -m unittest validation.departures.evening_test` from the repository root.
