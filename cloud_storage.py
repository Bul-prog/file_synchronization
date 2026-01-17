import os

import requests


class YandexDiskStorage:
    DISK_URL = "https://cloud-api.yandex.net/v1/disk"
    RESOURCES_URL = "https://cloud-api.yandex.net/v1/disk/resources"

    def __init__(self, token: str, remote_folder: str):
        self.headers = {"Authorization": f"OAuth {token}"}
        self.remote_folder = remote_folder.strip()
        self._check_access()
        self._create_folder_if_not_exists()

    def _check_access(self) -> None:
        response = requests.get(self.DISK_URL, headers=self.headers, timeout=15)
        if response.status_code == 401:
            raise ValueError("Неверный токен доступа к Яндекс.Диску (401 Unauthorized)")
        if response.status_code != 200:
            raise RuntimeError(
                f"Не удалось проверить доступ к Яндекс.Диску: {response.status_code} {response.text}"
            )

    def _create_folder_if_not_exists(self) -> None:
        params = {"path": self.remote_folder}
        response = requests.put(
            self.RESOURCES_URL, headers=self.headers, params=params, timeout=15
        )
        if response.status_code not in (201, 409):
            raise RuntimeError(
                f"Не удалось создать/проверить папку в облаке: {response.status_code} {response.text}"
            )

    def load(self, path: str) -> None:
        self._upload(path, overwrite=False)

    def reload(self, path: str) -> None:
        self._upload(path, overwrite=True)

    def delete(self, filename: str) -> None:
        params = {"path": f"{self.remote_folder}/{filename}", "permanently": "true"}
        response = requests.delete(
            self.RESOURCES_URL, headers=self.headers, params=params, timeout=15
        )
        if response.status_code not in (202, 204, 404):
            raise RuntimeError(
                f"Ошибка удаления {filename}: {response.status_code} {response.text}"
            )

    def get_info(self) -> dict:
        params = {"path": self.remote_folder}
        response = requests.get(
            self.RESOURCES_URL, headers=self.headers, params=params, timeout=15
        )
        response.raise_for_status()

        items = response.json().get("_embedded", {}).get("items", [])
        return {item["name"]: item["modified"] for item in items}

    def _upload(self, path: str, overwrite: bool) -> None:
        filename = os.path.basename(path)
        params = {
            "path": f"{self.remote_folder}/{filename}",
            "overwrite": str(overwrite).lower(),
        }

        response = requests.get(
            f"{self.RESOURCES_URL}/upload",
            headers=self.headers,
            params=params,
            timeout=15,
        )
        response.raise_for_status()
        upload_url = response.json()["href"]

        with open(path, "rb") as file:
            put_resp = requests.put(upload_url, files={"file": file}, timeout=60)
            put_resp.raise_for_status()
