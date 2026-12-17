from hubor_corpus.dedup import MIN_PARA, bucket_of, key64, norm, paragraph_keys, removed_web_copies

LONG = "Ez egy elég hosszú bekezdés, amely a deduplikáció tesztjéhez kell, és több mint száz karakterből áll, hogy számítson."


def test_norm_and_key():
    assert len(LONG) >= MIN_PARA
    assert norm("  Ez  Egy\tSor ") == "ez egy sor"
    assert key64(norm(LONG)) == key64(norm(LONG.upper().replace(" ", "  ")))


def test_paragraph_keys():
    text = "\n".join(["Rövid sor.", LONG, "Másik rövid.", LONG, LONG + " Más."])
    keys, intra = paragraph_keys(text)
    assert len(keys) == 2
    assert keys[0] == (key64(norm(LONG)), len(LONG))
    assert intra == len(LONG)


def test_removed_web_copies():
    assert removed_web_copies(3, 3, False, 20) == 2      # duplicate: one web copy stays
    assert removed_web_copies(30, 30, False, 20) == 30   # boilerplate: all go
    assert removed_web_copies(2, 3, True, 20) == 2       # Wikipedia or ParlaMint has it: web copies go
    assert removed_web_copies(0, 2, True, 20) == 0


def test_bucket_of():
    assert bucket_of(1) == "1" and bucket_of(2) == "2" and bucket_of(4) == "3-4"
    assert bucket_of(25) == "20-49" and bucket_of(5000) == "100+"


def test_strip_paragraphs_and_annotate():
    from hubor_corpus.dedup import annotate, strip_paragraphs
    other = LONG.replace("hosszú", "másik")
    text = "\n".join(["Cím", LONG, other, LONG])
    new, removed = strip_paragraphs(text, {key64(norm(other)): 3}, True)
    assert new == "\n".join(["Cím", LONG])
    assert removed == {3: len(other), 4: len(LONG)}
    new, removed = strip_paragraphs(text, {}, False)
    assert new == text and removed == {}
    assert annotate(text, {key64(norm(other)): 1}, True).splitlines()[2].startswith("[−boilerplate] ")


def test_doc_verdict():
    from hubor_corpus.dedup import doc_verdict
    body = "x" * 300
    assert doc_verdict(1000, body, 0, False, True) == "contamination"
    assert doc_verdict(1000, body, 0, True, False) == "exact-copy"
    assert doc_verdict(1000, body, 500, False, False) == "mostly-removed"
    assert doc_verdict(1000, "x" * 150, 100, False, False) == "too-short"
    assert doc_verdict(1000, body, 400, False, False) is None
    assert doc_verdict(150, "x" * 150, 0, False, False) is None


def test_contamination(tmp_path):
    from hubor_corpus.dedup import NGRAM, first_hit, protected_ngrams
    p = tmp_path / "d.md"
    p.write_text("user: Szia!\n\nhubi: " + " ".join(f"szó{i}" for i in range(20)) + "\n", encoding="utf-8")
    grams = protected_ngrams([p])
    firsts = {g[0] for g in grams}
    run = " ".join(f"szó{i}" for i in range(3, 3 + NGRAM))
    assert first_hit("Valami előtte. " + run.upper() + " és utána.", grams, firsts) == run
    assert first_hit(" ".join(f"szó{i}" for i in range(3, 3 + NGRAM - 1)), grams, firsts) is None


def test_plan_removals():
    import pyarrow as pa
    from hubor_corpus.dedup import plan_removals
    # Documents: article A=10 (1000 chars), listing L=20 (300), B=30 (500), Wikipedia W=1;
    # D1=40 and D2=50 have the same text; E=60 equals W's text.
    paras = pa.table({"key": [100, 100, 100, 200, 200, 300, 300, 400],
                      "src": [2, 2, 2, 0, 2, 2, 2, 2],
                      "doc": [10, 20, 30, 1, 10, 10, 20, 30],
                      "chars": [100, 100, 100, 120, 120, 150, 150, 200],
                      "file": [0, 1, 1, 9, 0, 0, 1, 1]},
                     schema=pa.schema([("key", pa.int64()), ("src", pa.int8()), ("doc", pa.int64()),
                                       ("chars", pa.int32()), ("file", pa.int32())]))
    docs = pa.table({"key": [1000, 2000, 3000, 4000, 5000, 5000, 4000],
                     "src": [2, 2, 2, 0, 2, 2, 2],
                     "chars": [1000, 300, 500, 2000, 400, 400, 2000],
                     "doc": [10, 20, 30, 1, 40, 50, 60],
                     "file": [0, 1, 1, 9, 2, 2, 2]},
                    schema=pa.schema([("key", pa.int64()), ("src", pa.int8()), ("chars", pa.int64()),
                                      ("doc", pa.int64()), ("file", pa.int32())]))
    remove, exact = plan_removals(paras, docs, threshold=3)
    got = {(d, k, r) for d, k, r in zip(remove["doc"].to_pylist(), remove["key"].to_pylist(),
                                        remove["reason"].to_pylist())}
    # Boilerplate (3 documents) goes everywhere, the Wikipedia copy from the web, and the lead
    # stays in the article (lower repeated share) and leaves the listing page.
    assert got == {(10, 100, 1), (20, 100, 1), (30, 100, 1), (10, 200, 2), (20, 300, 3)}
    assert set(exact["doc"].to_pylist()) == {50, 60}
