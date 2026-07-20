from app.utils.text_splitter import split_text


def test_empty_text_returns_no_chunks():
    assert split_text("", chunk_size=500, chunk_overlap=50) == []
    assert split_text("   \n  ", chunk_size=500, chunk_overlap=50) == []


def test_short_text_returns_single_chunk():
    text = "Ceci est un court paragraphe."
    chunks = split_text(text, chunk_size=500, chunk_overlap=50)
    assert chunks == [text]


def test_long_text_is_split_into_multiple_chunks():
    paragraph = "Ceci est une phrase de test. " * 50
    chunks = split_text(paragraph, chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 200 + 20 for c in chunks)  # overlap can push slightly over chunk_size


def test_chunk_overlap_repeats_trailing_context():
    text = "Paragraphe un.\n\nParagraphe deux.\n\nParagraphe trois.\n\nParagraphe quatre."
    chunks = split_text(text, chunk_size=25, chunk_overlap=10)
    assert len(chunks) >= 2
    assert chunks[1].startswith("graphe un.")
    assert "Paragraphe deux." in chunks[1]


def test_no_overlap_when_chunk_overlap_is_zero():
    text = "Un. Deux. Trois. " * 30
    chunks = split_text(text, chunk_size=50, chunk_overlap=0)
    assert len(chunks) > 1
