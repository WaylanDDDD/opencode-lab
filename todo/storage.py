import json
import os


class StorageError(Exception):
    """Базовое исключение модуля хранилища."""


class EmptyTitleError(StorageError):
    """Текст задачи пуст после обрезки пробелов."""


class DirectoryNotFoundError(StorageError):
    """Родительская директория файла хранилища не существует."""


class CorruptedFileError(StorageError):
    """Файл хранилища повреждён или имеет неверную структуру."""


class TaskNotFoundError(StorageError):
    """Задача с указанным id не найдена."""

    def __init__(self, task_id):
        self.task_id = task_id
        super().__init__(f"Задача #{task_id} не найдена")


def _validate_task(task):
    if not isinstance(task, dict):
        raise CorruptedFileError("Задача должна быть объектом")
    if set(task) != {"id", "title", "done"}:
        raise CorruptedFileError("Задача должна содержать ровно поля id, title, done")

    task_id = task["id"]
    title = task["title"]
    done = task["done"]

    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id <= 0:
        raise CorruptedFileError("id должен быть положительным целым числом")
    if not isinstance(title, str) or not title.strip():
        raise CorruptedFileError("title должен быть непустой строкой")
    if not isinstance(done, bool):
        raise CorruptedFileError("done должен быть булевым значением")


def _validate_tasks(tasks):
    if not isinstance(tasks, list):
        raise CorruptedFileError("Корневой элемент должен быть массивом")

    seen_ids = set()
    for task in tasks:
        _validate_task(task)
        if task["id"] in seen_ids:
            raise CorruptedFileError("id задач должны быть уникальны")
        seen_ids.add(task["id"])


def load_tasks(path):
    path = os.fspath(path)
    if not os.path.exists(path):
        return []

    try:
        with open(path, "r", encoding="utf-8") as file:
            raw = file.read()
    except (OSError, UnicodeDecodeError) as error:
        raise CorruptedFileError("Не удалось прочитать файл задач") from error

    if not raw.strip():
        raise CorruptedFileError("Файл задач пуст")

    try:
        tasks = json.loads(raw)
    except ValueError as error:
        raise CorruptedFileError("Файл задач содержит невалидный JSON") from error

    _validate_tasks(tasks)
    return tasks


def save_tasks(path, tasks):
    _validate_tasks(tasks)
    with open(os.fspath(path), "w", encoding="utf-8") as file:
        json.dump(tasks, file, ensure_ascii=False, indent=2)
        file.write("\n")


def add_task(path, title):
    cleaned = title.strip() if isinstance(title, str) else ""
    if not cleaned:
        raise EmptyTitleError("Текст задачи не может быть пустым")

    path = os.fspath(path)
    parent = os.path.dirname(path) or "."
    if not os.path.isdir(parent):
        raise DirectoryNotFoundError("Директория для файла не существует")

    tasks = load_tasks(path)
    new_id = max((task["id"] for task in tasks), default=0) + 1
    task = {"id": new_id, "title": cleaned, "done": False}
    tasks.append(task)
    save_tasks(path, tasks)
    return task


def list_tasks(path, status="pending"):
    tasks = load_tasks(path)

    if status == "pending":
        tasks = [task for task in tasks if not task["done"]]
    elif status == "done":
        tasks = [task for task in tasks if task["done"]]
    elif status != "all":
        raise ValueError(f"Неизвестный статус: {status}")

    return sorted(tasks, key=lambda task: task["id"], reverse=True)


def mark_done(path, task_id):
    tasks = load_tasks(path)

    for task in tasks:
        if task["id"] == task_id:
            if task["done"]:
                return task, False
            task["done"] = True
            save_tasks(path, tasks)
            return task, True

    raise TaskNotFoundError(task_id)


def delete_task(path, task_id):
    tasks = load_tasks(path)

    for index, task in enumerate(tasks):
        if task["id"] == task_id:
            removed = tasks.pop(index)
            save_tasks(path, tasks)
            return removed

    raise TaskNotFoundError(task_id)
