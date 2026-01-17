import logging
import os
import time

from dotenv import load_dotenv

from cloud_storage import YandexDiskStorage


def load_and_validate_config() -> dict:
    load_dotenv()

    required_vars = {
        "LOCAL_FOLDER": os.getenv("LOCAL_FOLDER"),
        "REMOTE_FOLDER": os.getenv("REMOTE_FOLDER"),
        "TOKEN": os.getenv("TOKEN"),
        "INTERVAL": os.getenv("INTERVAL"),
        "LOG_FILE": os.getenv("LOG_FILE"),
    }

    missing = [key for key, value in required_vars.items() if not value]
    if missing:
        raise ValueError(f"В файле .env отсутствуют параметры: {', '.join(missing)}")

    try:
        interval = int(required_vars["INTERVAL"])
        if interval <= 0:
            raise ValueError
    except ValueError:
        raise ValueError("Параметр INTERVAL должен быть положительным целым числом")

    return {
        "local_folder": required_vars["LOCAL_FOLDER"],
        "remote_folder": required_vars["REMOTE_FOLDER"],
        "token": required_vars["TOKEN"],
        "interval": interval,
        "log_file": required_vars["LOG_FILE"],
    }


def setup_logging(log_file: str, folder: str) -> None:
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8"
    )
    logging.info("Запуск программы. Синхронизируемая папка: %s", folder)


def scan_local(folder: str) -> dict:
    files = {}
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            files[name] = os.path.getmtime(path)
    return files


def upload_new(filename: str, folder: str, storage) -> None:
    try:
        storage.load(os.path.join(folder, filename))
        logging.info("Загружен новый файл: %s", filename)
    except Exception as error:
        logging.error("Ошибка загрузки %s: %s", filename, error)


def reload_file(filename: str, folder: str, storage) -> None:
    try:
        storage.reload(os.path.join(folder, filename))
        logging.info("Обновлён файл: %s", filename)
    except Exception as error:
        logging.error("Ошибка обновления %s: %s", filename, error)


def delete_file(filename: str, storage) -> None:
    try:
        storage.delete(filename)
        logging.info("Удалён файл из облака: %s", filename)
    except Exception as error:
        logging.error("Ошибка удаления %s: %s", filename, error)


def initial_sync(local_state: dict, storage, folder: str) -> None:
    logging.info("Начата первичная синхронизация")

    try:
        remote_state = storage.get_info()
    except Exception as error:
        logging.error("Не удалось получить список файлов из облака: %s", error)
        return

    for filename in local_state:
        reload_file(filename, folder, storage)

    for filename in remote_state:
        if filename not in local_state:
            delete_file(filename, storage)

    logging.info("Первичная синхронизация завершена")


def sync(old: dict, new: dict, folder: str, storage) -> None:
    for name in new:
        if name not in old:
            upload_new(name, folder, storage)
        elif new[name] != old[name]:
            reload_file(name, folder, storage)

    for name in old:
        if name not in new:
            delete_file(name, storage)


def main() -> None:
    try:
        config = load_and_validate_config()
    except ValueError as error:
        print(f"Ошибка в настройках .env: {error}")
        return

    if not os.path.exists(config["local_folder"]):
        print(f"Локальная папка не существует: {config['local_folder']}")
        return

    try:
        storage = YandexDiskStorage(
            config["token"], config["remote_folder"]
        )
    except Exception as error:
        print(f"Ошибка подключения к Яндекс.Диску: {error}")
        return

    setup_logging(config["log_file"], config["local_folder"])

    previous_state = scan_local(config["local_folder"])
    initial_sync(previous_state, storage, config["local_folder"])

    while True:
        try:
            current_state = scan_local(config["local_folder"])
            sync(previous_state, current_state, config["local_folder"], storage)
            previous_state = current_state
            time.sleep(config["interval"])
        except Exception as error:
            logging.error("Ошибка синхронизации: %s", error)


if __name__ == "__main__":
    main()
