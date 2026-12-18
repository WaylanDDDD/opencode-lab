import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def make_task(task_id, title="task", done=False):
    return {"id": task_id, "title": title, "done": done}


def run_todo(tmp_path, *args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    return subprocess.run(
        [sys.executable, "-m", "todo", *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )


def write_tasks(path, tasks):
    path.write_text(json.dumps(tasks, ensure_ascii=False), encoding="utf-8")


def read_tasks(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_add_creates_task_with_trimmed_title(tmp_path):
    path = tmp_path / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "add", "  купить хлеб  ")

    assert result.returncode == 0
    assert result.stdout == "Добавлена: [ ] 1: купить хлеб\n"
    assert result.stderr == ""
    assert read_tasks(path) == [make_task(1, "купить хлеб")]


def test_add_uses_max_id_plus_one(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(3), make_task(7)])

    result = run_todo(tmp_path, "--file", str(path), "add", "new")

    assert result.returncode == 0
    assert result.stdout == "Добавлена: [ ] 8: new\n"
    assert read_tasks(path)[-1] == make_task(8, "new")


def test_add_empty_title_error(tmp_path):
    path = tmp_path / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "add", "   ")

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "Ошибка: текст задачи не может быть пустым\n"
    assert not path.exists()


def test_add_empty_title_checked_before_missing_directory(tmp_path):
    path = tmp_path / "missing" / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "add", "  ")

    assert result.returncode == 1
    assert result.stderr == "Ошибка: текст задачи не может быть пустым\n"


def test_add_missing_directory_error(tmp_path):
    path = tmp_path / "missing" / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "add", "task")

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "Ошибка: директория для файла не существует\n"
    assert not path.parent.exists()


def test_add_corrupted_file_error_and_untouched(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text("not json", encoding="utf-8")

    result = run_todo(tmp_path, "--file", str(path), "add", "task")

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "Ошибка: файл задач повреждён\n"
    assert path.read_text(encoding="utf-8") == "not json"


def test_list_default_pending_sorted_desc(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(
        path,
        [
            make_task(1, "a"),
            make_task(2, "b", done=True),
            make_task(3, "c"),
        ],
    )

    result = run_todo(tmp_path, "--file", str(path), "list")

    assert result.returncode == 0
    assert result.stdout == "[ ] 3: c\n[ ] 1: a\n"
    assert result.stderr == ""


@pytest.mark.parametrize(
    "status, expected",
    [
        ("all", "[ ] 3: c\n[x] 2: b\n[ ] 1: a\n"),
        ("done", "[x] 2: b\n"),
    ],
)
def test_list_filters(tmp_path, status, expected):
    path = tmp_path / "tasks.json"
    write_tasks(
        path,
        [
            make_task(1, "a"),
            make_task(2, "b", done=True),
            make_task(3, "c"),
        ],
    )

    result = run_todo(tmp_path, "--file", str(path), "list", "--status", status)

    assert result.returncode == 0
    assert result.stdout == expected


def test_list_missing_file_does_not_create(tmp_path):
    path = tmp_path / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "list")

    assert result.returncode == 0
    assert result.stdout == "Список задач пуст\n"
    assert result.stderr == ""
    assert not path.exists()


def test_list_no_matching_tasks(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a", done=True)])

    result = run_todo(tmp_path, "--file", str(path), "list", "--status", "pending")

    assert result.returncode == 0
    assert result.stdout == "Список задач пуст\n"


def test_list_corrupted_file_error(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text("broken", encoding="utf-8")

    result = run_todo(tmp_path, "--file", str(path), "list")

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "Ошибка: файл задач повреждён\n"


def test_done_marks_task(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a")])

    result = run_todo(tmp_path, "--file", str(path), "done", "1")

    assert result.returncode == 0
    assert result.stdout == "Выполнена: [x] 1: a\n"
    assert result.stderr == ""
    assert read_tasks(path) == [make_task(1, "a", done=True)]


def test_done_already_done_does_not_change_file(tmp_path):
    path = tmp_path / "tasks.json"
    content = json.dumps([make_task(1, "a", done=True)], ensure_ascii=False)
    path.write_text(content, encoding="utf-8")

    result = run_todo(tmp_path, "--file", str(path), "done", "1")

    assert result.returncode == 0
    assert result.stdout == "Задача #1 уже выполнена\n"
    assert path.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("task_id", ["2", "0", "-1"])
def test_done_unknown_id_error(tmp_path, task_id):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a")])

    result = run_todo(tmp_path, "--file", str(path), "done", task_id)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"Ошибка: задача #{task_id} не найдена\n"


def test_done_missing_file_error(tmp_path):
    path = tmp_path / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "done", "1")

    assert result.returncode == 1
    assert result.stderr == "Ошибка: задача #1 не найдена\n"
    assert not path.exists()


def test_done_corrupted_file_error(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text("broken", encoding="utf-8")

    result = run_todo(tmp_path, "--file", str(path), "done", "1")

    assert result.returncode == 1
    assert result.stderr == "Ошибка: файл задач повреждён\n"


def test_delete_removes_task(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a"), make_task(2, "b")])

    result = run_todo(tmp_path, "--file", str(path), "delete", "1")

    assert result.returncode == 0
    assert result.stdout == "Удалена задача #1\n"
    assert result.stderr == ""
    assert read_tasks(path) == [make_task(2, "b")]


def test_delete_last_task_writes_empty_array(tmp_path):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a")])

    result = run_todo(tmp_path, "--file", str(path), "delete", "1")

    assert result.returncode == 0
    assert result.stdout == "Удалена задача #1\n"
    assert path.exists()
    assert read_tasks(path) == []


@pytest.mark.parametrize("task_id", ["2", "0", "-1"])
def test_delete_unknown_id_error(tmp_path, task_id):
    path = tmp_path / "tasks.json"
    write_tasks(path, [make_task(1, "a")])

    result = run_todo(tmp_path, "--file", str(path), "delete", task_id)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"Ошибка: задача #{task_id} не найдена\n"


def test_delete_missing_file_error(tmp_path):
    path = tmp_path / "tasks.json"

    result = run_todo(tmp_path, "--file", str(path), "delete", "1")

    assert result.returncode == 1
    assert result.stderr == "Ошибка: задача #1 не найдена\n"
    assert not path.exists()


def test_delete_corrupted_file_error(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text("broken", encoding="utf-8")

    result = run_todo(tmp_path, "--file", str(path), "delete", "1")

    assert result.returncode == 1
    assert result.stderr == "Ошибка: файл задач повреждён\n"


def test_default_path_uses_tasks_json_in_cwd(tmp_path):
    result = run_todo(tmp_path, "add", "task")

    assert result.returncode == 0
    path = tmp_path / "tasks.json"
    assert path.exists()
    assert read_tasks(path) == [make_task(1, "task")]


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["unknown"],
        ["--unknown"],
        ["add"],
        ["done"],
        ["done", "abc"],
        ["delete"],
        ["delete", "abc"],
        ["list", "--status", "invalid"],
        ["list", "--status"],
    ],
)
def test_syntax_errors_return_code_2(tmp_path, args):
    result = run_todo(tmp_path, *args)

    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr != ""


def test_main_module_entrypoint(tmp_path):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    path = tmp_path / "tasks.json"
    subprocess.run(
        [sys.executable, "-m", "todo", "--file", str(path), "add", "a"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    result = run_todo(tmp_path, "--file", str(path), "list", "--status", "all")

    assert result.returncode == 0
    assert result.stdout == "[ ] 1: a\n"
