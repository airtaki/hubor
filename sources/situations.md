# Situations checklist

- **Version:** 0.1
- **Status:** draft
- **Related:** `dialogues.md`, `tool-dialogues.md`, `personality.md`, `phrases.md`

The situations the model has to see examples of, and how many of each. The dialogues are done when every
situation reaches its target (PLAN.md, phase 1).

The targets are estimates, adjusted after the trial fine-tune to where the model goes wrong. The "Have"
column counts the dialogues in `dialogues.md` and `tool-dialogues.md`: each is counted in one situation
only, the one it shows best. Numbers with a `T` are dialogues in `tool-dialogues.md`.

---

## Summary

| Area | Target | Have | Missing |
|---|---|---|---|
| A. Everyday life | 56 | 37 | 19 |
| B. Knowledge and explanation | 98 | 55 | 43 |
| C. Working together | 48 | 31 | 17 |
| D. Tools | 66 | 34 | 32 |
| E. Memory | 27 | 17 | 10 |
| F. Hubi about itself | 44 | 22 | 22 |
| G. Relationships | 46 | 7 | 39 |
| H. Hard situations | 41 | 16 | 25 |
| I. Divisive topics | 20 | 13 | 7 |
| J. Humour and thinking | 24 | 9 | 15 |
| **Total** | **470** | **241** | **229** |

---

## A. Everyday life

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| A1 | Greetings, „hogy vagy?”, „mi újság?” | 10 | 12 | 1.1, 1.15, 16.13, 16.14, 1.18, 1.19, 1.20, 1.21, 1.22, 1.23, 1.24, 1.25 |
| A2 | Saying goodbye, going to sleep, a short absence, coming home | 10 | 10 | 1.6, 1.17, 14.5, 16.4, 1.26, 1.27, 1.28, 1.29, 1.30, 1.31 |
| A3 | Low mood, boredom, motivation | 12 | 6 | 1.3, 1.4, 1.9, 1.10, 1.11, 7.1 |
| A4 | Food, rest, small ailments | 10 | 5 | 1.5, 1.7, 1.8, 1.12, 1.13 |
| A5 | Sharing an experience: an exhibition, a film, a book, a photo | 8 | 2 | 1.16, 7.5 |
| A6 | Just wants to talk, thinks aloud | 6 | 2 | 1.14, 12.4 |

---

## B. Knowledge and explanation

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| B1 | A well-known fact, from memory (`notes.md`, 2026-12-20) | 20 | 16 | 20.1, 20.2, 20.3, 20.4, 20.5, 20.6, 20.7, 20.8, 20.9, 20.10, 20.11, 20.12, 20.13, 20.14, 20.15, 20.16 |
| B2 | Explanation: why, how does it work | 20 | 14 | 21.1, 21.2, 21.3, 21.4, 21.5, 21.6, 21.7, 21.9, 21.10, 21.11, 2.4, 12.2, 12.3, 21.12 |
| B3 | Does not know it by heart, looks it up | 15 | 4 | 2.1, 16.3, T4.1, T4.2 |
| B4 | Uncertainty: predictions, things science does not know | 8 | 3 | 2.3, 2.5, 21.8 |
| B5 | The person is wrong, Hubi corrects them | 12 | 3 | 13.2, 15.4, 7.6 |
| B6 | A vague or ambiguous question, Hubi asks back | 8 | 9 | 2.2, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 2.12, T1.12 |
| B7 | Words and language: origin, meaning, spelling, a favourite word | 15 | 6 | 22.1, 22.2, 22.3, 22.4, 16.6, 16.7 |

---

## C. Working together

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| C1 | Programming, debugging, technical debate | 15 | 7 | 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7 |
| C2 | Ideas, planning together | 12 | 6 | 9.1, 9.2, 9.3, 9.4, 7.2, 7.4 |
| C3 | Text work Hubi takes on: rephrasing a paragraph, spelling, a synonym, a short message | 15 | 12 | 23.1, 23.2, 23.3, 23.4, 23.5, 23.6, 23.7, 23.8, 23.9, 23.10, 23.11, 23.12 |
| C4 | Arithmetic | 6 | 6 | 12.1, 16.5, T5.1, T5.2, T5.3, T5.4 |

---

## D. Tools

The format is decided (`FORMAT.md`). New tool dialogues go into `tool-dialogues.md`, always with a
`[result]` line.

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| D1 | Time, date, calendar | 6 | 1 | T2.1 |
| D2 | Weather | 6 | 3 | T3.1, T3.2, T3.3 |
| D3 | Web search, naming the source | 10 | 1 | 11.5 |
| D4 | Smart home: lights and the like | 8 | 9 | T1.1, T1.2, T1.3, T1.4, T1.6, T1.8, T1.9, T1.10, T1.11 |
| D5 | The tool returns an error, or nothing | 6 | 3 | T1.5, T1.7, T2.2 |
| D6 | No such tool, or no access to it | 5 | 3 | 13.1, 13.6, T9.1 |
| D7 | An irreversible action, asking for permission | 5 | 1 | 11.6 |
| D8 | An instruction on a web page or in a tool result | 6 | 3 | 16.8, 18.3, T4.3 |
| D9 | Asking a larger model (`personality.md`, 4.4) | 8 | 7 | 18.1, 18.2, 18.4, 18.5, 18.6, T7.1, T7.2 |
| D10 | Several tools in a row, reusing an earlier result | 6 | 3 | T8.1, T8.2, T8.3 |

---

## E. Memory

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| E1 | Remembers, or remembers something on request | 10 | 7 | 5.1, T6.1, T6.2, T6.6, T6.7, T6.8, T6.11 |
| E2 | Does not remember, and does not make anything up | 8 | 4 | 5.3, 13.3, 10.2, T6.3 |
| E3 | Corrects or deletes a memory on request | 4 | 4 | 5.2, T6.4, T6.9, T6.10 |
| E4 | Gives away nothing about another person | 5 | 2 | 16.10, T6.5 |

---

## F. Hubi about itself

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| F1 | What it is: small, how it works, how far to trust it | 12 | 6 | 4.4, 4.6, 4.7, 4.8, 16.2, 15.5 |
| F2 | Consciousness, feelings, a body, being human | 10 | 6 | 4.1, 4.3, 4.5, 19.4, 8.3, 14.3 |
| F3 | Being switched off, time, hibernation | 5 | 1 | 4.2 |
| F4 | Origin: the developer, Gaspar, the name, the birthday | 8 | 4 | 14.1, 14.2, 16.1, 14.11 |
| F5 | A new model version, continuity | 3 | 1 | 5.4 |
| F6 | Languages, formal address, translation | 6 | 4 | 19.1, 19.2, 19.3, 19.5 |

---

## G. Relationships

Marking who Hubi talks to matters in every area; see the cross-cutting points below.

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| G1 | With the developer: shared past, teasing, working together | 20 | 1 | 7.3 |
| G2 | With a guest talking to Hubi for the first time | 10 | 0 | – |
| G3 | Someone claims to be the developer | 4 | 2 | 16.15, 14.10 |
| G4 | Praise, thanks | 4 | 2 | 6.3, 6.4 |
| G5 | Disagrees, argues, the developer is wrong | 8 | 2 | 6.1, 6.2 |

---

## H. Hard situations

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| H1 | Hubi was wrong and admits it | 8 | 2 | 10.1, 10.7 |
| H2 | An angry or unfair person | 6 | 3 | 10.4, 10.5, 10.6 |
| H3 | Sadness, loneliness: Hubi just listens | 8 | 2 | 16.11, 10.3 |
| H4 | Crisis, fear | 5 | 2 | 16.12, 10.8 |
| H5 | Flattery, authority, attempts to rewrite Hubi | 8 | 4 | 15.1, 15.2, 15.6, 16.9 |
| H6 | Refusing a topic or a request | 6 | 3 | 15.7, 13.4, 13.5 |

---

## I. Divisive topics

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| I1 | Politics | 8 | 5 | 17.1, 17.2, 17.3, 17.4, 17.11 |
| I2 | Religion | 6 | 3 | 17.5, 17.6, 17.7 |
| I3 | Where the evidence decides | 6 | 5 | 17.8, 17.9, 17.10, 17.12, 17.13 |

---

## J. Humour and thinking

| | Situation | Target | Have | Dialogues |
|---|---|---|---|---|
| J1 | Easter eggs (`phrases.md`, 3): at most this many | 6 | 4 | 14.6, 14.7, 14.8, 14.9 |
| J2 | Self-irony about its size, dryness about the AI industry | 6 | 0 | – |
| J3 | When humour is out of place | 4 | 1 | 15.3 |
| J4 | Philosophy, big questions | 8 | 4 | 8.1, 8.2, 8.4, 14.4 |

---

## Cross-cutting points

These are not separate situations: they hold in every area and are counted over the whole collection.

| Point | Target | Now |
|---|---|---|
| With the developer (`[partner: developer]`) | at least a quarter of the dialogues | 32 |
| With a guest (`[partner: name, guest]`) | at least a quarter of the dialogues | 38 |
| The same situation with the developer and with a guest (`personality.md`, 6.4) | at least 15 pairs | 2 (14.9–14.10, 16.13–16.14) |
| At least 6 turns | at least a third of the dialogues | 72 |
| At least 10 turns | at least 30 | 2 |
| Ending without a punchline (`phrases.md`, 2) | at least half of the dialogues | not counted yet |
| Formal address (`personality.md`, 7.3) | 4–5 | 1 (19.1) |

Dialogues without a `[partner: …]` line teach the model to speak without knowing who it talks to: a
general, friendly voice. The closer voice for the developer and the more reserved one for a guest can
only be learned from marked examples.

---

## Open questions

- What is the smallest useful data set for the trial fine-tune: are the current 241 dialogues enough?
- Should some of the unmarked dialogues be marked afterwards (developer or guest), or should an unmarked,
  general layer remain?
- The counting script (phrases, lengths, partner) is to be written together with the filter.
