from pathlib import Path

from hubor_corpus.parlamint import read_sitting, sitting_files

DATA = Path(__file__).parent / "data"


def test_read_sitting():
    files = sitting_files(DATA)
    assert [f.name for f in files] == ["ParlaMint-HU_2015-02-16.txt"]
    doc, counts = read_sitting(files[0])
    assert doc["id"] == "ParlaMint-HU_2015-02-16" and doc["date"] == "2015-02-16"
    assert doc["text"] == ("Tisztelt Országgyűlés! Megnyitom az ülést.\n"
                           "Köszönöm a szót. Ez egy második felszólalás.")
    assert counts["speeches"] == 2 and counts["foreign_speeches"] == 1
    assert counts["note_chars"] == len("[[Taps.]]") + len("[[Derültség.]]")
