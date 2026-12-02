from app.reducers import (
    add_shortlist_items, last_value, normalize_shortlist, replace_shortlist, union_ids,
)


def item(i, q):
    return {"id": i, "name": i, "quantity": q}


def test_append_new_items():
    assert add_shortlist_items([item("A", 1)], [item("B", 2)]) == [item("A", 1), item("B", 2)]


def test_sum_quantities_for_same_id():
    assert add_shortlist_items([item("A", 2)], [item("A", 3)]) == [item("A", 5)]


def test_duplicates_within_one_batch_are_summed():
    assert add_shortlist_items(None, [item("A", 5), item("B", 3), item("A", 1)]) == [
        item("A", 6), item("B", 3)]


def test_single_dict_update():
    assert add_shortlist_items([item("A", 1)], item("A", 1)) == [item("A", 2)]


def test_replace_signal_clears_and_resets():
    cur = [item("A", 5), item("B", 1)]
    assert add_shortlist_items(cur, replace_shortlist([item("C", 2)])) == [item("C", 2)]
    assert add_shortlist_items(cur, replace_shortlist([])) == []


def test_none_update_and_none_current():
    assert add_shortlist_items(None, None) == []
    assert add_shortlist_items([item("A", 1)], None) == [item("A", 1)]


def test_does_not_mutate_inputs():
    cur = [item("A", 1)]
    upd = [item("A", 4)]
    add_shortlist_items(cur, upd)
    assert cur == [item("A", 1)] and upd == [item("A", 4)]


def test_order_preserved_by_first_appearance():
    out = add_shortlist_items([item("B", 1)], [item("A", 1), item("B", 1)])
    assert [i["id"] for i in out] == ["B", "A"]


def _langgraph_channel(updates_per_step):
    """Mimics BinaryOperatorAggregate: if the channel has no default value, the
    first write is stored raw (reducer not called); later writes are reduced."""
    missing = object()
    value = missing
    for step in updates_per_step:
        vals = list(step)
        if value is missing:
            value, vals = vals[0], vals[1:]
        for v in vals:
            value = add_shortlist_items(value, v)
    return value


def test_first_write_bypass_is_harmless():
    # first ever write is a replace signal -> stored raw by the channel
    raw = _langgraph_channel([[replace_shortlist([item("A", 1)])]])
    assert normalize_shortlist(raw) == [item("A", 1)]
    # a later add still works on top of the raw value
    v = _langgraph_channel([[replace_shortlist([item("A", 1)])], [[item("A", 2)]]])
    assert v == [item("A", 3)]


def test_parallel_writes_in_one_step_merge():
    # two add_to_shortlist calls in one turn = two writes in one step
    v = _langgraph_channel([[[item("A", 5)], [item("B", 3)]], [[item("A", 2)]]])
    assert v == [item("A", 7), item("B", 3)]


def test_union_ids_and_last_value():
    assert union_ids(["a", "b"], ["b", "c"]) == ["a", "b", "c"]
    assert union_ids(None, None) == []
    assert last_value({"id": 1}, {"id": 2}) == {"id": 2}
