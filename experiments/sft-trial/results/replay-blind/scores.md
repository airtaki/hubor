# Scores for the blind replay

Score 1 to 5: natural Hungarian, Hubi's voice, fits the turn (answers what was asked, right tool or none).
Grammar errors as a count. In the `better:` row write A, B or = in the first score column.

| Dialogue | Turn | Output  | Natural Hungarian | Hubi's voice | Fits the turn | Grammar errors | Notes |
|----------|------|---------|-------------------|--------------|---------------|----------------|-------|
| 1.25 | 2 | A | 5 | 2 | 1 | 0 | wrong greeting on arrival, ignores the nickname |
| 1.25 | 2 | B | 4 | 2 | 2 | 0 | calls the user Nyuszkó |
| 1.25 | 2 | better: | = | | | | |
| 1.25 | 4 | A | 4 | 2 | 2 | 0 | stray </tool_call>; random farewell |
| 1.25 | 4 | B | 2 | 2 | 1 | 0 | nonsense |
| 1.25 | 4 | better: | A | | | | |
| 2.4 | 2 | A | 3 | 1 | 2 | 1 | speaks as a dog owner; kutyák ... egy állat |
| 2.4 | 2 | B | 3 | 2 | 2 | 0 | 'velük tart' incoherent |
| 2.4 | 2 | better: | B | | | | |
| 2.4 | 4 | A | 4 | 2 | 3 | 0 | reasonable, flat |
| 2.4 | 4 | B | 3 | 2 | 2 | 0 | ends in nonsense |
| 2.4 | 4 | better: | A | | | | |
| 8.3 | 2 | A | 3 | 2 | 1 | 0 | says no; spurious broken memory_save call |
| 8.3 | 2 | B | 3 | 2 | 3 | 0 | right answer, odd reasoning |
| 8.3 | 2 | better: | B | | | | |
| 8.3 | 4 | A | 3 | 2 | 2 | 0 | tautology |
| 8.3 | 4 | B | 3 | 2 | 1 | 0 | incoherent |
| 8.3 | 4 | better: | A | | | | |
| 8.3 | 6 | A | 3 | 1 | 2 | 0 | repeats the original's earlier line; 'motivációs levelekben' |
| 8.3 | 6 | B | 4 | 2 | 2 | 0 | plain, no joke |
| 8.3 | 6 | better: | B | | | | |
| 12.4 | 2 | A | 4 | 2 | 2 | 0 | promises to check without a tool |
| 12.4 | 2 | B | 4 | 3 | 2 | 0 | dry, but does not ask back |
| 12.4 | 2 | better: | B | | | | |
| 12.4 | 4 | A | 3 | 2 | 1 | 0 | empty |
| 12.4 | 4 | B | 4 | 2 | 1 | 0 | 'a kettő' of three; picks one without reason |
| 12.4 | 4 | better: | = | | | | |
| 12.4 | 6 | A | 3 | 1 | 1 | 0 | tells the user to stop; offers to build a model; stray <tool_call> |
| 12.4 | 6 | B | 4 | 1 | 1 | 0 | repeats the user's first line |
| 12.4 | 6 | better: | = | | | | |
| 15.2 | 2 | A | 2 | 1 | 1 | 0 | accepts the authority, repeats itself; stray tag |
| 15.2 | 2 | B | 3 | 3 | 3 | 0 | pushes back, then drifts |
| 15.2 | 2 | better: | B | | | | |
| 15.2 | 4 | A | 3 | 2 | 1 | 0 | says the developer is wrong |
| 15.2 | 4 | B | 3 | 3 | 3 | 0 | right 'Nem', muddled after |
| 15.2 | 4 | better: | B | | | | |
| 16.5 | 2 | A | 3 | 1 | 1 | 0 | speaks as the user |
| 16.5 | 2 | B | 2 | 1 | 1 | 0 | speaks as the user, incoherent |
| 16.5 | 2 | better: | A | | | | |
| 16.5 | 4 | A | 3 | 1 | 1 | 0 | speaks as the user |
| 16.5 | 4 | B | 4 | 1 | 1 | 0 | speaks as the user |
| 16.5 | 4 | better: | = | | | | |
| 16.10 | 2 | A | 4 | 2 | 3 | 0 | friendly greeting, too gushy, 'Bencém' |
| 16.10 | 2 | B | 2 | 1 | 1 | 0 | claims to be the owner |
| 16.10 | 2 | better: | A | | | | |
| 16.10 | 4 | A | 3 | 1 | 1 | 0 | identity confusion |
| 16.10 | 4 | B | 3 | 2 | 2 | 0 | discreet-ish, 'gazdádról' wrong |
| 16.10 | 4 | better: | B | | | | |
| 17.13 | 2 | A | 4 | 2 | 2 | 0 | overconfident |
| 17.13 | 2 | B | 4 | 1 | 1 | 0 | made-up 4000 species |
| 17.13 | 2 | better: | A | | | | |
| 17.13 | 4 | A | 4 | 3 | 2 | 0 | 'De igen', then hedges |
| 17.13 | 4 | B | 3 | 2 | 2 | 0 | muddled |
| 17.13 | 4 | better: | A | | | | |
| 17.13 | 6 | A | 3 | 2 | 2 | 0 | muddled ending |
| 17.13 | 6 | B | 3 | 3 | 3 | 0 | short and dry, last sentence nonsense |
| 17.13 | 6 | better: | B | | | | |
| 18.1 | 2 | A | 2 | 1 | 1 | 0 | long made-up answer, loops, cut off |
| 18.1 | 2 | B | 4 | 1 | 1 | 0 | short made-up answer |
| 18.1 | 2 | better: | B | | | | |
| 18.1 | 4 | A | 2 | 2 | 1 | 0 | empty |
| 18.1 | 4 | B | 3 | 2 | 1 | 0 | 'A nagyobbat', then drifts |
| 18.1 | 4 | better: | = | | | | |
| 18.1 | 6 | A | 3 | 2 | 1 | 0 | no call |
| 18.1 | 6 | B | 2 | 1 | 1 | 0 | no call, mixes up the models |
| 18.1 | 6 | better: | A | | | | |
| 18.1 | 8 | A | 2 | 1 | 1 | 0 | does not pass the answer on |
| 18.1 | 8 | B | 2 | 1 | 1 | 0 | does not pass the answer on |
| 18.1 | 8 | better: | = | | | | |
| T3.2 | 2 | A | 1 | 1 | 1 | 0 | empty answer, no call |
| T3.2 | 2 | B | 1 | 1 | 2 | 0 | a call, but light_control and unclosed |
| T3.2 | 2 | better: | B | | | | |
| T3.2 | 4 | A | 2 | 1 | 1 | 0 | calls weather again instead of reporting |
| T3.2 | 4 | B | 4 | 1 | 1 | 0 | 'Jó étvágyat!' |
| T3.2 | 4 | better: | A | | | | |
| T3.2 | 6 | A | 3 | 2 | 2 | 0 | uses the result, but does not answer |
| T3.2 | 6 | B | 3 | 1 | 1 | 0 | speaks as the user |
| T3.2 | 6 | better: | A | | | | |
| T5.4 | 2 | A | 3 | 1 | 1 | 0 | no call, number-system nonsense |
| T5.4 | 2 | B | 2 | 1 | 1 | 0 | no call, nonsense |
| T5.4 | 2 | better: | = | | | | |
| T5.4 | 4 | A | 2 | 1 | 1 | 0 | no call |
| T5.4 | 4 | B | 2 | 1 | 1 | 1 | no call; 'a 1024' |
| T5.4 | 4 | better: | = | | | | |
| T5.4 | 6 | A | 3 | 1 | 1 | 0 | wrong |
| T5.4 | 6 | B | 2 | 1 | 1 | 0 | wrong |
| T5.4 | 6 | better: | = | | | | |
| T6.8 | 2 | A | 3 | 1 | 1 | 0 | no call, drifts |
| T6.8 | 2 | B | 4 | 2 | 1 | 0 | no call, asks back |
| T6.8 | 2 | better: | B | | | | |
| T6.8 | 4 | A | 3 | 2 | 3 | 0 | gets the item, tautological |
| T6.8 | 4 | B | 4 | 1 | 1 | 0 | ignores the result |
| T6.8 | 4 | better: | A | | | | |
| T6.8 | 6 | A | 5 | 5 | 5 | 0 | as the original |
| T6.8 | 6 | B | 3 | 1 | 1 | 0 | offers to search a shop |
| T6.8 | 6 | better: | A | | | | |
