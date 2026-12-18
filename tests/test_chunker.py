from contractlens.chunker import split_clauses


def test_splits_on_article_headings_and_keeps_pages():
    pages = [
        "Preamble text\nArticle 1 - Purpose\nPurpose text",
        "Article 2 - Payment\nThe Customer shall pay.\n3.1 Late payment\nInterest applies.",
    ]
    clauses = split_clauses(pages)

    assert [c.heading for c in clauses] == [
        "Preamble", "Article 1 - Purpose", "Article 2 - Payment", "3.1 Late payment",
    ]
    assert [c.page for c in clauses] == [1, 1, 2, 2]
    assert clauses[2].text == "The Customer shall pay."


def test_long_clause_is_split_on_paragraphs():
    long_text = "\n\n".join(["word " * 100] * 5)
    clauses = split_clauses([long_text], max_chars=1200)
    assert len(clauses) > 1
    assert all(len(c.text) <= 1200 for c in clauses)


def test_ignores_empty_pages():
    assert split_clauses(["", "  \n "]) == []
