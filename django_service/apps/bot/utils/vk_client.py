import io
import logging
import time
from typing import Any, Dict, List, Optional, Generator
import requests
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

VK_API_URL = "https://api.vk.com/method/"
DEFAULT_API_VERSION = "5.199"
DEFAULT_TIMEOUT = 10
MAX_RETRIES = 10
RETRY_DELAY = 0.5


class UserInfo(BaseModel):
    id: int
    first_name: str
    last_name: str
    sex: int = 0
    bdate: Optional[str] = None


class ResolvedObject(BaseModel):
    object_id: int
    type: str


class VKClientError(Exception):

    pass


class VKApiError(VKClientError):

    def __init__(self, method: str, error_code: int, error_msg: str):
        self.method = method
        self.error_code = error_code
        self.error_msg = error_msg
        super().__init__(f"VK API Error on '{method}': [{error_code}] {error_msg}")


class VKClient:
    def __init__(self, token: str, version: str = DEFAULT_API_VERSION):
        if not token:
            raise ValueError("VK token must be provided.")
        self.token = token
        self.version = version
        self.session = requests.Session()

    def _request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        if params is None:
            params = {}

        params["access_token"] = self.token
        params["v"] = self.version

        url = f"{VK_API_URL}{method}"
        last_exception = None

        for attempt in range(MAX_RETRIES):
            try:
                response = self.session.post(url, data=params, timeout=DEFAULT_TIMEOUT)
                response.raise_for_status()

                data = response.json()

                if "response" in data:
                    return data["response"]

                if "error" in data:
                    error_info = data["error"]
                    error_code = error_info.get("error_code")
                    error_msg = error_info.get("error_msg")

                    if error_code == 6:
                        time.sleep(RETRY_DELAY * (2**attempt))
                        continue

                    raise VKApiError(method, error_code, error_msg)

                raise VKClientError(f"Unexpected VK API response format: {data}")

            except requests.RequestException as e:
                last_exception = e
                logger.warning(
                    f"Request error on attempt {attempt + 1} for '{method}': {e}. Retrying..."
                )
                time.sleep(RETRY_DELAY * (2**attempt))
                continue

        raise VKClientError(
            f"Failed to execute VK method '{method}' after {MAX_RETRIES} attempts."
        ) from last_exception

    def _get_all_items(
        self, method: str, params: Dict[str, Any], items_per_request: int = 200
    ) -> Generator[Dict, None, None]:
        offset = 0
        params["count"] = items_per_request

        while True:
            try:
                response = self._request(method, {**params, "offset": offset})
                if not response or not response.get("items"):
                    break

                items = response["items"]
                for item in items:
                    yield item

                if len(items) < items_per_request:
                    break

                offset += items_per_request
                time.sleep(0.34)  # Обязательная задержка для методов VK API
            except VKApiError as e:
                logger.error(f"Ошибка при получении пачки данных из '{method}': {e}")
                break

    def get_users(self, user_ids: List[int], fields: List[str]) -> List[UserInfo]:
        user_ids_str = ",".join(map(str, user_ids))
        fields_str = ",".join(fields)
        response = self._request(
            "users.get", {"user_ids": user_ids_str, "fields": fields_str}
        )
        return [UserInfo.model_validate(u) for u in response]

    def get_group_members(
        self, group_id: str, filter_str: Optional[str] = None
    ) -> Generator[Dict, None, None]:
        params = {"group_id": group_id}
        if filter_str:
            params["filter"] = filter_str

        yield from self._get_all_items(
            "groups.getMembers", params, items_per_request=1000
        )

    def send_message(
        self,
        peer_ids: List[int],
        message: str,
        keyboard: Optional[str] = None,
        attachment: Optional[str] = None,
    ) -> List[Dict]:
        params = {
            "peer_ids": ",".join(map(str, peer_ids)),
            "message": message,
            "random_id": 0,
        }
        if keyboard:
            params["keyboard"] = keyboard
        if attachment:
            params["attachment"] = attachment
        return self._request("messages.send", params)

    def edit_message(
        self,
        peer_id: int,
        conversation_message_id: int,
        message: str,
        keyboard: Optional[str] = None,
    ) -> int:
        params = {
            "peer_id": peer_id,
            "conversation_message_id": conversation_message_id,
            "message": message,
        }
        if keyboard:
            params["keyboard"] = keyboard
        return self._request("messages.edit", params)

    def send_message_event_answer(self, event_id: str, user_id: int, peer_id: int):
        params = {"event_id": event_id, "user_id": user_id, "peer_id": peer_id}
        return self._request("messages.sendMessageEventAnswer", params)

    def resolve_screen_name(self, screen_name: str) -> Optional[ResolvedObject]:
        try:
            response = self._request(
                "utils.resolveScreenName", {"screen_name": screen_name}
            )
            if response:
                return ResolvedObject.model_validate(response)
        except VKApiError as e:
            if e.error_code == 113:
                return None
            raise e
        return None

    def upload_document(
        self, peer_id: int, file_io: io.BytesIO, filename: str
    ) -> Optional[str]:
        try:
            upload_server_info = self._request(
                "docs.getMessagesUploadServer", {"type": "doc", "peer_id": peer_id}
            )
            upload_url = upload_server_info.get("upload_url")
            if not upload_url:
                raise VKClientError("Failed to get document upload URL.")

            response = self.session.post(
                upload_url, files={"file": (filename, file_io.getvalue())}
            )
            response.raise_for_status()
            upload_result = response.json()
            file_field = upload_result.get("file")
            if not file_field:
                raise VKClientError(f"File upload failed. Response: {upload_result}")

            saved_doc_info = self._request(
                "docs.save", {"file": file_field, "title": filename}
            )
            doc = saved_doc_info.get("doc")
            if not doc:
                raise VKClientError(f"Document save failed. Response: {saved_doc_info}")

            return f"doc{doc['owner_id']}_{doc['id']}"

        except (VKClientError, VKApiError, requests.RequestException) as e:
            logger.error(
                f"Failed to upload document for peer_id {peer_id}: {e}", exc_info=True
            )
            return None
