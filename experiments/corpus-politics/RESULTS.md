# Political balance (phase 4.6)

Step 4.6 of [`PLAN.md`](../../PLAN.md). Code: [`corpus/hubor_corpus/politics.py`](../../corpus/hubor_corpus/politics.py).
Input: the deduplicated v1 (`~/data/hubor/work/dedup/v1`, run 2026-12-17-151746 of
[corpus-dedup](../corpus-dedup/RESULTS.md)).

## The numbers behind the decision

Measured on the deduplicated v1 before planning, with scripts outside the repo:

- The listed news sites hold 1.13B characters, 10% of the web part. Most of it is not domestic
  politics: by the first path segment of the URL, index.hu is 36% foreign news and 23% sport with 3%
  `belfold`, origo.hu has 4% `itthon`, 24.hu 7% `belfold` and `kozelet`; hvg.hu is 25% `itthon`.
- A rough keyword rule (party names, politicians, and generic words such as `miniszterelnök` and
  `ellenzék`) flagged as domestic politics about 64M characters on critical sites, 4M on
  government-aligned ones, 15M on sites that changed sides, 6M on public and other news, and 100M on
  web pages outside the news list (blogs, local news, forums), whose leaning is unknown. About 190M
  characters, 1.7% of the web part.
- ParlaMint holds 230M characters of parliamentary speech: 38% by members of the governing coalition,
  45% by the opposition, 17% by the chair, guests and members without a party status.
- On the news sites, government-aligned text is scarce before 2014 and the larger part after 2021.

## Decision, by the developer on 2026-12-17

Option B of the plan: **daily domestic political text leaves the web part, whichever side it is
on.** Political knowledge then comes from ParlaMint (both sides, first hand) and Wikipedia; Hubi can
search for the rest. The news sites' other sections stay. The rejected option A was a quota per side
on the news sites: it would leave the 100M characters outside the list untouched, needs an alignment
per site and year, and equal amounts would not make equal voices.

## Method

1. **Terms:** [`corpus/lists/politics-terms.tsv`](../../corpus/lists/politics-terms.tsv), drafted by
   Claude and reviewed by the developer: Hungarian parties, national politicians of 2002 to 2024 and
   Hungarian institutions, case-sensitive, at a word start. Generic words are left out so that foreign
   politics and local news do not count.
2. **Measure** (`measure`): matches per web document; the share flagged per news alignment for a
   grid of thresholds (at least h matches and d per 1000 characters); match counts per term in every
   20th file; a blind reading of 20 flagged documents, 20 near ones (at least one match, not
   flagged) and 20 unflagged news documents, scored "domestic politics: yes, partly, no" before the
   key is opened.
3. **Threshold:** proposed from the reading, approved by the developer.
4. **Select** (`select`): flagged web documents are dropped; Wikipedia and ParlaMint are linked
   unchanged; output `~/data/hubor/work/politics/v1/`.

## Expectations for the measurement, written before it

- At the default threshold (3 matches and 0.5 per 1000 characters): 1.0 to 1.5% of the web characters
  flagged; critical sites 10 to 14% of their characters, government-aligned 5 to 10%, changed 3 to 5%,
  pages outside the list 0.7 to 1.2%. Fewer than the rough rule, which also counted generic words.
- Blind reading: at least 17 of 20 flagged documents read as domestic politics (yes or partly); at most
  3 of 20 unflagged news documents read as "yes".
- Time: 1 to 3 minutes.

## Measurement 2026-12-17-154033 (draft list)

[`summary.md`](results/2026-12-17-154033/summary.md), 77 s. At the default threshold, 3 matches
and 0.5 per 1000 characters:

| | Expected | Measured |
|---|---|---|
| All web characters flagged | 1.0 to 1.5% | 0.83% (91.9M) ✗ |
| Critical sites | 10 to 14% | 10.88% ✓ |
| Government-aligned sites | 5 to 10% | 2.25% ✗ |
| Sites that changed sides | 3 to 5% | 0.97% ✗ |
| Pages outside the list | 0.7 to 1.2% | 0.32% ✗ |
| Time | 1 to 3 minutes | 77 s ✓ |

Blind reading ([`scores.md`](results/2026-12-17-154033/scores.md), scored by Claude before the key):

| Stratum | yes | partly | no |
|---|---|---|---|
| flagged | 14 | 2 | 4 |
| near (1+ match, not flagged) | 4 | 4 | 12 |
| unflagged news | 0 | 0 | 20 |

- Flagged documents read as politics 16 of 20 times, under the 17 expected. The four "no": a Kúria
  ceremony on the court's own site, a local news aggregator and an 888.hu article on Taiwan whose
  related-article teasers carry the names, and an hvg.hu piece on the swimming federation that, read in
  full, is in part about political appointments in sport.
- The near stratum holds politics the rule misses: a Fidesz MEP written as "fideszes" (the list was
  case-sensitive and had only "Fidesz"), a satirical letter to the president without names, a short
  item on Karácsony Gergely, a blog on a Fidesz lawsuit.
- No unflagged news document read as politics.

**The open question is symmetry.** The rule flags 10.9% of the critical sites' text and 2.3% of the
government-aligned sites'. That may be what the sites hold, or government-aligned writing may name
people differently (surname only, "a baloldal", "Brüsszel") and slip through, which would tilt what
is left.

## Revised list and second measurement

The list was revised: the lower-case party adjectives `fidesz…`, `jobbikos`, `momentumos` added,
`Kúria` taken out (court news is not daily politics). A second measurement follows, with a new
command, `sides`: a blind reading of 15 unflagged documents from government-aligned sites and 15 from
critical sites, mixed, scored before the key is opened.

Expectations, written before it: 0.85 to 1.0% of the web characters flagged; the critical and
government-aligned shares rise by less than a point each. In the side reading, if the rule tilts,
the government-aligned side shows at least 3 more documents read as politics (yes or partly) than the
critical side; if it does not, the two are within 2 of each other.

## Measurement 2026-12-17-154336 (revised list)

[`summary.md`](results/2026-12-17-154336/summary.md), 75 s. At the default threshold: 0.86% of the
web characters flagged (94.8M), within the expected 0.85 to 1.0% ✓; critical sites 11.29%,
government-aligned 2.37%, changed 1.02%, pages outside the list 0.33%. Both side shares rose by less
than half a point ✓.

Side reading ([`sides-scores.md`](results/2026-12-17-154336/sides-scores.md), 15 unflagged documents
per side, scored by Claude before the key):

| Side | yes | partly | no |
|---|---|---|---|
| government-aligned | 0 | 0 | 15 |
| critical | 0 | 4 | 11 |

**No tilt toward the government side.** None of the 15 unflagged government-aligned documents reads
as domestic politics; on the critical side four read as "partly": economic policy articles on hvg.hu
(a budget demand from Brussels, state money for church schools), an old Soros interview and a short
item on the EP party ranking. The rule leaves slightly more politics on the critical side, not less.
The gap in flagged shares (11.3% against 2.4%) is what the sites hold: in the dedup sample the
government-aligned sites' text is mostly foreign news, migration abroad and tag pages, and
`magyarnemzet`, `mno`, `origo` and `hirtv`, which carry most government-aligned domestic news, count
under "changed" for their government years.

## Proposed threshold

3 matches and 0.5 per 1000 characters, the default. The stricter cells of the grid keep long
political articles that name a few people many times; the looser one (0.25) adds mostly long mixed
pages and aggregators. Expected effect of the selection: 94.8M characters out, 0.86% of the web part,
the v1 stays at about 2.8B tokens.

## Selection 2026-12-17-155817

Approved by the developer: the reviewed term list and the default threshold, 3 matches and 0.5 per
1000 characters. [`summary.md`](results/2026-12-17-155817/summary.md), 4 s.

| | Expected | Measured |
|---|---|---|
| Web characters out | 94.8M, 0.86% | 94,832,486, 0.86% ✓ |
| Web documents out | | 17,884 (0.50%) |
| Critical sites' share of the web text | | 4.41% → 3.95% |
| Government-aligned sites' share | | 0.60% → 0.59% |

Output: `~/data/hubor/work/politics/v1/` (FineWeb2-HQ 3,553,159 documents and 10,951,464,553
characters, 5.2 GB; Wikipedia and ParlaMint hard-linked unchanged from the deduplicated v1).

**Conclusion.** Daily domestic politics is out of the web part. The rule catches it well on the news
sites (16 of 20 flagged documents were politics in the first reading, no unflagged news document was)
and leaves no more politics on the government-aligned side than on the critical side. What stays is
political text the list does not name: articles that refer to people only by surname or office, and
economic policy news. Political knowledge now comes from ParlaMint and Wikipedia.

**Size.** v1 now holds 12.56B characters: web 10.95B, Wikipedia 1.38B, ParlaMint 0.23B. At the
4.6 characters per token assumed so far this is about 2.7B tokens, under the 3 to 8B planned for v1
but above the 2.5B the 125M pilot needs. The real count comes with the tokenizer (phase 5).
