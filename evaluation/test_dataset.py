import pytest

from scripts import generate, validate


def test_published_dataset():
    validate.validate()


def test_rebuild(tmp_path, monkeypatch):
    root = generate.ROOT
    monkeypatch.setattr(generate, "ROOT", tmp_path)
    monkeypatch.setattr(generate, "CASES", tmp_path / "datasets/synthetic")
    pairs, questions = [], []
    for case in sorted(validate.CASES):
        group, records = generate.generate(case)
        pairs.extend(group)
        questions.extend(records)
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert path.read_bytes() == (root / path.relative_to(tmp_path)).read_bytes()
    assert pairs == validate.read(root / "evaluation/pairs.json")
    assert questions == validate.read(root / "evaluation/questions.json")


@pytest.mark.parametrize("error", ["case", "excerpt", "location", "label"])
def test_reject_corruption(monkeypatch, error):
    original = validate.read

    def corrupted(path):
        data = original(path)
        if path.name == "pairs.json":
            if error == "label":
                data[0]["label"] = "compatible"
            elif error == "case":
                data[0]["left"][0] = data[20]["left"][0]
            else:
                data[0]["left"][0][error] = "invalid"
        return data

    monkeypatch.setattr(validate, "read", corrupted)
    with pytest.raises(AssertionError):
        validate.validate()

