import json

import pytest

from todo import storage


def write_text(path, content):
    path.write_text(content, encoding="utf-8")


def make_task(task_id, title="task", done=False):
    return {"id": task_id, "title": title, "done": done}


def test_add_creates_file_and_returns_task(tmp_path):
    path = tmp_path / "tasks.json"

    task = storage.add_task(path, "  купить хлеб  ")

    assert task == {"id": 1, "title": "купить хлеб", "done": False}
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == [task]


def test_add_writes_readable_utf8_json(tmp_path):
    path = tmp_path / "tasks.json"

    storage.add_task(path, "проверка кириллицы")

    raw = path.read_text(encoding="utf-8")
    assert "проверка кириллицы" in raw
    assert "\\u" not in raw
    assert "\n" in raw


def test_add_uses_max_id_plus_one(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(3), make_task(7)]))

    task = storage.add_task(path, "new")

    assert task["id"] == 8


def test_add_starts_from_one_when_empty_file(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "[]")

    assert storage.add_task(path, "first")["id"] == 1


def test_add_reuses_id_after_max_deleted(tmp_path):
    path = tmp_path / "tasks.json"
    storage.add_task(path, "one")
    storage.add_task(path, "two")
    storage.delete_task(path, 2)

    assert storage.add_task(path, "again")["id"] == 2


def test_add_rejects_empty_title_without_touching_file(tmp_path):
    path = tmp_path / "tasks.json"

    with pytest.raises(storage.EmptyTitleError):
        storage.add_task(path, "   \n\t ")

    assert not path.exists()


def test_add_rejects_missing_parent_directory(tmp_path):
    path = tmp_path / "missing" / "tasks.json"

    with pytest.raises(storage.DirectoryNotFoundError):
        storage.add_task(path, "task")

    assert not path.exists()


def test_add_does_not_overwrite_corrupted_file(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "not json")

    with pytest.raises(storage.CorruptedFileError):
        storage.add_task(path, "task")

    assert path.read_text(encoding="utf-8") == "not json"


def test_load_empty_array(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "[]")

    assert storage.load_tasks(path) == []


def test_load_missing_file_returns_empty_list(tmp_path):
    path = tmp_path / "tasks.json"

    assert storage.load_tasks(path) == []
    assert not path.exists()


def test_load_valid_tasks(tmp_path):
    path = tmp_path / "tasks.json"
    tasks = [make_task(1, "a"), make_task(2, "b", done=True)]
    write_text(path, json.dumps(tasks, ensure_ascii=False))

    assert storage.load_tasks(path) == tasks


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not json",
        "{}",
        "null",
        "123",
        '"string"',
        "[1, 2]",
        '[{"id": 1, "title": "a"}]',
        '[{"id": 1, "title": "a", "done": false, "extra": 1}]',
        '[{"id": 0, "title": "a", "done": false}]',
        '[{"id": -1, "title": "a", "done": false}]',
        '[{"id": true, "title": "a", "done": false}]',
        '[{"id": 1.0, "title": "a", "done": false}]',
        '[{"id": "1", "title": "a", "done": false}]',
        '[{"id": 1, "title": "", "done": false}]',
        '[{"id": 1, "title": "   ", "done": false}]',
        '[{"id": 1, "title": 5, "done": false}]',
        '[{"id": 1, "title": "a", "done": 0}]',
        '[{"id": 1, "title": "a", "done": "false"}]',
        '[{"id": 1, "title": "a", "done": false}, {"id": 1, "title": "b", "done": false}]',
    ],
)
def test_load_corrupted_file_raises(tmp_path, content):
    path = tmp_path / "tasks.json"
    write_text(path, content)

    with pytest.raises(storage.CorruptedFileError):
        storage.load_tasks(path)


def test_list_defaults_to_pending_sorted_desc(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(
        path,
        json.dumps(
            [
                make_task(1, "a"),
                make_task(2, "b", done=True),
                make_task(3, "c"),
            ]
        ),
    )

    result = storage.list_tasks(path)

    assert [task["id"] for task in result] == [3, 1]


def test_list_filters(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(
        path,
        json.dumps(
            [
                make_task(1, "a"),
                make_task(2, "b", done=True),
                make_task(3, "c"),
            ]
        ),
    )

    assert [t["id"] for t in storage.list_tasks(path, "pending")] == [3, 1]
    assert [t["id"] for t in storage.list_tasks(path, "done")] == [2]
    assert [t["id"] for t in storage.list_tasks(path, "all")] == [3, 2, 1]


def test_list_missing_file_returns_empty_and_does_not_create(tmp_path):
    path = tmp_path / "tasks.json"

    assert storage.list_tasks(path) == []
    assert not path.exists()


def test_list_corrupted_file_raises(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "broken")

    with pytest.raises(storage.CorruptedFileError):
        storage.list_tasks(path)


def test_mark_done_missing_file_raises_not_found(tmp_path):
    path = tmp_path / "tasks.json"

    with pytest.raises(storage.TaskNotFoundError) as exc:
        storage.mark_done(path, 1)

    assert exc.value.task_id == 1
    assert not path.exists()


def test_mark_done_unknown_id_raises_not_found(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(1)]))

    for task_id in (2, 0, -1):
        with pytest.raises(storage.TaskNotFoundError) as exc:
            storage.mark_done(path, task_id)
        assert exc.value.task_id == task_id


def test_mark_done_already_done_returns_unchanged(tmp_path):
    path = tmp_path / "tasks.json"
    content = json.dumps([make_task(1, "a", done=True)])
    write_text(path, content)

    task, changed = storage.mark_done(path, 1)

    assert task == make_task(1, "a", done=True)
    assert changed is False
    assert path.read_text(encoding="utf-8") == content


def test_mark_done_sets_flag_and_saves(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(1, "a"), make_task(2, "b")]))

    task, changed = storage.mark_done(path, 2)

    assert task == make_task(2, "b", done=True)
    assert changed is True
    assert json.loads(path.read_text(encoding="utf-8")) == [
        make_task(1, "a"),
        make_task(2, "b", done=True),
    ]


def test_mark_done_corrupted_file_raises(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "broken")

    with pytest.raises(storage.CorruptedFileError):
        storage.mark_done(path, 1)


def test_delete_missing_file_raises_not_found(tmp_path):
    path = tmp_path / "tasks.json"

    with pytest.raises(storage.TaskNotFoundError) as exc:
        storage.delete_task(path, 1)

    assert exc.value.task_id == 1
    assert not path.exists()


def test_delete_unknown_id_raises_not_found(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(1)]))

    for task_id in (2, 0, -1):
        with pytest.raises(storage.TaskNotFoundError) as exc:
            storage.delete_task(path, task_id)
        assert exc.value.task_id == task_id


def test_delete_removes_and_saves(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(1, "a"), make_task(2, "b")]))

    removed = storage.delete_task(path, 1)

    assert removed == make_task(1, "a")
    assert json.loads(path.read_text(encoding="utf-8")) == [make_task(2, "b")]


def test_delete_last_task_writes_empty_array(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, json.dumps([make_task(1, "a")]))

    storage.delete_task(path, 1)

    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == []


def test_delete_corrupted_file_raises(tmp_path):
    path = tmp_path / "tasks.json"
    write_text(path, "broken")

    with pytest.raises(storage.CorruptedFileError):
        storage.delete_task(path, 1)
