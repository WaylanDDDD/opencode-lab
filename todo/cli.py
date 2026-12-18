import argparse
import sys

from todo import storage

DEFAULT_FILE = "tasks.json"


def build_parser():
    parser = argparse.ArgumentParser(prog="todo")
    parser.add_argument("--file", default=DEFAULT_FILE)
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add")
    add_parser.add_argument("title")

    list_parser = subparsers.add_parser("list")
    list_parser.add_argument(
        "--status",
        choices=["all", "pending", "done"],
        default="pending",
    )

    done_parser = subparsers.add_parser("done")
    done_parser.add_argument("id", type=int)

    delete_parser = subparsers.add_parser("delete")
    delete_parser.add_argument("id", type=int)

    return parser


def _error_message(error):
    if isinstance(error, storage.EmptyTitleError):
        return "Ошибка: текст задачи не может быть пустым"
    if isinstance(error, storage.DirectoryNotFoundError):
        return "Ошибка: директория для файла не существует"
    if isinstance(error, storage.CorruptedFileError):
        return "Ошибка: файл задач повреждён"
    if isinstance(error, storage.TaskNotFoundError):
        return f"Ошибка: задача #{error.task_id} не найдена"
    return f"Ошибка: {error}"


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "add":
            task = storage.add_task(args.file, args.title)
            print(f"Добавлена: [ ] {task['id']}: {task['title']}")
        elif args.command == "list":
            tasks = storage.list_tasks(args.file, args.status)
            if not tasks:
                print("Список задач пуст")
            else:
                for task in tasks:
                    marker = "x" if task["done"] else " "
                    print(f"[{marker}] {task['id']}: {task['title']}")
        elif args.command == "done":
            task, changed = storage.mark_done(args.file, args.id)
            if changed:
                print(f"Выполнена: [x] {task['id']}: {task['title']}")
            else:
                print(f"Задача #{args.id} уже выполнена")
        elif args.command == "delete":
            storage.delete_task(args.file, args.id)
            print(f"Удалена задача #{args.id}")
    except (storage.StorageError, OSError) as error:
        print(_error_message(error), file=sys.stderr)
        return 1

    return 0
