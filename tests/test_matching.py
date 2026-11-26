import pytest

from app.services.matching import cosine_similarity, rank_images


def image(image_id, name, vector):
    return {"id": image_id, "file_name": name, "subject_key": "x",
            "confidence": 0.9, "vector": vector}


def test_identical_vectors():
    assert cosine_similarity([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)


def test_orthogonal_vectors():
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_opposite_vectors():
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)


def test_ignores_vector_length():
    assert cosine_similarity([1, 2, 3], [2, 4, 6]) == pytest.approx(1.0)


def test_zero_vector_gives_zero():
    assert cosine_similarity([0, 0], [1, 2]) == 0.0


def test_size_mismatch_raises():
    with pytest.raises(ValueError):
        cosine_similarity([1, 2], [1, 2, 3])


def test_rank_orders_best_first():
    images = [image(1, "far.jpg", [0, 1]), image(2, "near.jpg", [1, 0.1]), image(3, "mid.jpg", [1, 1])]
    ranked = rank_images([1.0, 0.0], images)
    assert [c.file_name for c in ranked] == ["near.jpg", "mid.jpg", "far.jpg"]


def test_ties_break_by_file_name():
    images = [image(1, "b.jpg", [1, 0]), image(2, "a.jpg", [1, 0])]
    ranked = rank_images([1.0, 0.0], images)
    assert [c.file_name for c in ranked] == ["a.jpg", "b.jpg"]