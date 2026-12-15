# HUBOR

An experiment in how good a small language model can get at one thing: Hungarian.

HUBOR is a small language model, trained from scratch, primarily on Hungarian text, on a single Mac
Studio. The agent built on it is **Hubi**: a character of its own, not a generic assistant.

## Goals

- **Native Hungarian.** Correct spelling, inflection and word order, in Hungarian learned from Hungarian
  text, not translated from English.
- **Knows little, but knows it well.** Facts come from tools (calculator, date, weather, web search), not
  from the model's memory. When Hubi cannot answer, it says so instead of guessing.
- **A character of its own.** Hubi's personality is designed before training, as carefully as a character
  in a novel, and trained into the model itself, not described in a prompt.
- **Security from the start.** Tool results are treated as data, never as instructions, and the model is
  tested against prompt injection.
- **Local and private.** Training and inference run on one machine at home, so no conversation leaves
  it. Training runs can take weeks and survive a power cut.

## Status

Planning. The expectations and Hubi's character come first, so there is no code or model yet.

## Background

HUBOR follows [Gaspar](https://github.com/airtaki/gaspar), a character-level GPT trained from scratch on
the 1908 Hungarian Károli Bible (10.8M parameters, 1.37 bits per character). Its measurements and
lessons, from residual connections to fair evaluation and tokenizing Hungarian, are the starting point
here.

## Magyarul

A HUBOR egy kicsi, a nulláról, elsősorban magyar szövegen tanított nyelvi modell, amely egyetlen Mac
Studión készül. A rá épülő ágens Hubi, egy gondosan megtervezett, saját karakter. A cél nem az, hogy
a nagy modellekkel versenyezzen, hanem hogy kiderüljön: mennyire lehet jó egy kis modell egyetlen
dologban, a magyar nyelvben.
