from graphbench.dataset import batches


def test_batches_preserve_rows():
    rows = [{"id": i} for i in range(5)]
    grouped = list(batches(rows, 2))
    assert [len(x) for x in grouped] == [2, 2, 1]
    assert [r for group in grouped for r in group] == rows
