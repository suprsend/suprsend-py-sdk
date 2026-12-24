import time
import uuid
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, overload

from .constants import (
    IDENTITY_SINGLE_EVENT_MAX_APPARENT_SIZE_IN_BYTES,
    IDENTITY_SINGLE_EVENT_MAX_APPARENT_SIZE_IN_BYTES_READABLE,
)
from .exception import InputValueError
from .logger import ss_logger
from .subscriber_helper import _SubscriberInternalHelper
from .utils import (
    get_apparent_identity_event_size,
)

if TYPE_CHECKING:
    from .sdkinstance import Suprsend

_UNSET = object()


class SubscriberFactory:
    def __init__(self, config: "Suprsend") -> None:
        self.config = config

    def new(self, distinct_id: str | None = None) -> "Subscriber":
        return self.get_instance(distinct_id)

    def get_instance(self, distinct_id: str | None = None) -> "Subscriber":
        if not isinstance(distinct_id, (str,)):
            raise InputValueError("distinct_id must be a string. an Id which uniquely identify a user in your app")
        distinct_id = distinct_id.strip()
        if not distinct_id:
            raise InputValueError("distinct_id must be passed")
        # -----
        return Subscriber(self.config, distinct_id)


class Subscriber:
    def __init__(self, config: "Suprsend", distinct_id: str) -> None:
        self.config = config
        self.distinct_id = distinct_id
        self.__url = "{}event/".format(self.config.base_url)
        #
        self.__errors: list[str] = []
        self.__info: list[str] = []
        self.user_operations: list[dict[str, Any]] = []
        self._helper = _SubscriberInternalHelper()
        self.__warnings_list: list[str] = []

    @property
    def warnings(self) -> list[str]:
        return self.__info

    @property
    def errors(self) -> list[str]:
        return self.__errors

    def get_event(self) -> dict[str, Any]:
        return {
            "$schema": "2",
            "$insert_id": str(uuid.uuid4()),
            "$time": int(time.time() * 1000),
            "env": self.config.workspace_identifier(),
            "distinct_id": self.distinct_id,
            "$user_operations": self.user_operations,
            "properties": {"$ss_sdk_version": self.config.user_agent},
        }

    def as_json(self) -> dict[str, Any]:
        event_dict = {
            "distinct_id": self.distinct_id,
            "$user_operations": self.user_operations,
            "warnings": self.__warnings_list,
        }
        # -----
        return event_dict

    def validate_event_size(self, event_dict: dict[str, Any]) -> tuple[dict[str, Any], int]:
        apparent_size = get_apparent_identity_event_size(event_dict)
        if apparent_size > IDENTITY_SINGLE_EVENT_MAX_APPARENT_SIZE_IN_BYTES:
            raise InputValueError(
                f"User Event size too big - {apparent_size} Bytes, "
                f"must not cross {IDENTITY_SINGLE_EVENT_MAX_APPARENT_SIZE_IN_BYTES_READABLE}"
            )
        # ----
        return event_dict, apparent_size

    def validate_body(self, is_part_of_bulk: bool = False) -> list[str]:
        self.__warnings_list = []
        if self.__info:
            msg = f"[distinct_id: {self.distinct_id}]" + "\n".join(self.__info)
            self.__warnings_list.append(msg)
            ss_logger.warning("validate body info: %s", msg)

        if self.__errors:
            msg = f"[distinct_id: {self.distinct_id}]" + "\n".join(self.__errors)
            self.__warnings_list.append(msg)
            if is_part_of_bulk:
                # print on console in case of bulk-api
                ss_logger.error("validate_body error. %s", msg)
            else:
                # raise error in case of single api
                # raise InputValueError(err_msg)  # Removed exception throwing, let backend handle it
                ss_logger.error("validate_body error. %s", msg)
        # ------
        return self.__warnings_list

    def save(self) -> dict[str, Any]:
        try:
            self.validate_body(is_part_of_bulk=False)
            event = self.get_event()
            # --- validate event size
            ev, size = self.validate_event_size(event)
            resp = self.config.request("POST", self.__url, event)
        except Exception as ex:
            error_str = ex.__str__()
            return {
                "success": False,
                "status": "fail",
                "status_code": 500,
                "message": error_str,
            }
        else:
            ok_response = resp.status_code // 100 == 2
            if ok_response:
                return {
                    "success": True,
                    "status": "success",
                    "status_code": resp.status_code,
                    "message": resp.text,
                }
            else:
                return {
                    "success": False,
                    "status": "fail",
                    "status_code": resp.status_code,
                    "message": resp.text,
                }

    def _collect_event(self) -> None:
        resp = self._helper.get_identity_event()
        if resp["errors"]:
            self.__errors.extend(resp["errors"])
        if resp["info"]:
            self.__info.extend(resp["info"])
        if resp["event"]:
            self.user_operations.append(resp["event"])

    @overload
    def append(self, arg1: str, arg2: Any) -> None: ...

    @overload
    def append(self, arg1: dict[str, Any]) -> None: ...

    def append(self, arg1: str | dict[str, Any], arg2: Any = _UNSET) -> None:
        """
        Usage:
        1. append(k, v)
        2. append({k1: v1, k2: v2})

        :param arg1: one of [str, dict]
        :param arg2: required if arg1 is string
        :return:
        """
        caller = "append"
        if not isinstance(arg1, (str, dict)):
            self.__errors.append(f"[{caller}] arg1 must be either string or a dict")
            return
        if isinstance(arg1, (str,)):
            if arg2 is _UNSET:
                self.__errors.append(f"[{caller}] if arg1 is a string, then arg2 must be passed")
                return
            else:
                self._helper._append_kv(arg1, arg2, {}, caller=caller)
                self._collect_event()
        else:
            for k, v in arg1.items():
                self._helper._append_kv(k, v, arg1, caller=caller)
            # --
            self._collect_event()

    @overload
    def set(self, arg1: str, arg2: Any) -> None: ...

    @overload
    def set(self, arg1: dict[str, Any]) -> None: ...

    def set(self, arg1: str | dict[str, Any], arg2: Any = _UNSET) -> None:
        """
        1. set(k, v)
        2. set({k1: v1, k2: v2})

        :param arg1: required, one of  [str, dict]
        :param arg2: required if arg1 is str
        :return:
        """
        caller = "set"
        if not isinstance(arg1, (str, dict)):
            self.__errors.append(f"[{caller}] arg1 must be String or a dict")
            return
        if isinstance(arg1, (str,)):
            if arg2 is _UNSET:
                self.__errors.append(f"[{caller}] if arg1 is a string, then arg2 must be passed")
                return
            else:
                self._helper._set_kv(arg1, arg2, caller=caller)
                self._collect_event()
        else:
            for k, v in arg1.items():
                self._helper._set_kv(k, v, caller=caller)
            # --
            self._collect_event()

    @overload
    def set_once(self, arg1: str, arg2: Any) -> None: ...

    @overload
    def set_once(self, arg1: dict[str, Any]) -> None: ...

    def set_once(self, arg1: str | dict[str, Any], arg2: Any = _UNSET) -> None:
        """
        1. set_once(k, v)
        2. set_once({k1: v1, k2: v2})

        :param arg1: required, one of  [str, dict]
        :param arg2: required if arg1 is str
        :return:
        """
        caller = "set_once"
        if not isinstance(arg1, (str, dict)):
            self.__errors.append(f"[{caller}] arg1 must be String or a dict")
            return
        if isinstance(arg1, (str,)):
            if arg2 is _UNSET:
                self.__errors.append(f"[{caller}] if arg1 is a string, then arg2 must be passed")
                return
            else:
                self._helper._set_once_kv(arg1, arg2, caller=caller)
                self._collect_event()
        else:
            for k, v in arg1.items():
                self._helper._set_once_kv(k, v, caller=caller)
            # --
            self._collect_event()

    @overload
    def increment(self, arg1: str, arg2: int | float) -> None: ...

    @overload
    def increment(self, arg1: dict[str, int] | dict[str, float] | dict[str, int | float]) -> None: ...

    def increment(
        self,
        arg1: str | dict[str, int] | dict[str, float] | dict[str, int | float],
        arg2: int | float | None = None,
    ) -> None:
        """
        1. increment(k, v)
        2. increment({k1: v1, k2: v2})

        :param arg1: required, one of  [str, dict]
        :param arg2: required if arg1 is str
        :return:
        """
        caller = "increment"
        if not isinstance(arg1, (str, dict)):
            self.__errors.append(f"[{caller}] arg1 must be String or a dict")
            return
        if isinstance(arg1, (str,)):
            if arg2 is None:
                self.__errors.append(f"[{caller}] if arg1 is a string, then arg2 must be passed")
                return
            else:
                self._helper._increment_kv(arg1, arg2, caller=caller)
                self._collect_event()
        else:
            for k, v in arg1.items():
                self._helper._increment_kv(k, v, caller=caller)
            # --
            self._collect_event()

    @overload
    def remove(self, arg1: str, arg2: Any) -> None: ...

    @overload
    def remove(self, arg1: dict[str, Any]) -> None: ...

    def remove(self, arg1: str | dict[str, Any], arg2: Any = _UNSET) -> None:
        """
        Usage:
        1. remove(k, v)
        2. remove({k1: v1, k2: v2})

        :param arg1: one of [str, dict]
        :param arg2: required if arg1 is string
        :return:
        """
        caller = "remove"
        if not isinstance(arg1, (str, dict)):
            self.__errors.append(f"[{caller}] arg1 must be either string or a dict")
            return
        if isinstance(arg1, (str,)):
            if arg2 is _UNSET:
                self.__errors.append(f"[{caller}] if arg1 is a string, then arg2 must be passed")
                return
            else:
                self._helper._remove_kv(arg1, arg2, {}, caller=caller)
                self._collect_event()
        else:
            for k, v in arg1.items():
                self._helper._remove_kv(k, v, arg1, caller=caller)
            # --
            self._collect_event()

    def unset(self, key: str | Iterable[str]) -> None:
        """
        Usage:
        1. unset(k)
        2. unset([k1, k2])

        :param key: one of [str, list[str]]
        :return:
        """
        caller = "unset"
        if not isinstance(key, (str, list, tuple, set)):
            self.__errors.append(f"[{caller}] key must be either String or List[string]")
            return
        if isinstance(key, (str,)):
            self._helper._unset_k(key, caller=caller)
            self._collect_event()
        else:
            for k in key:
                self._helper._unset_k(k, caller=caller)
            # --
            self._collect_event()

    # ------------------------ Preferred language
    def set_preferred_language(self, lang_code: str) -> None:
        """
        :param lang_code:
        :return:
        """
        caller = "set_preferred_language"
        self._helper._set_preferred_language(lang_code, caller=caller)
        self._collect_event()

    # ------------------------ Locale
    def set_locale(self, locale_code: str) -> None:
        """
        :param locale_code:
        :return:
        """
        caller = "set_locale"
        self._helper._set_locale(locale_code, caller=caller)
        self._collect_event()

    # ------------------------ Timezone
    def set_timezone(self, timezone: str) -> None:
        """
        :param timezone:
        :return:
        """
        caller = "set_timezone"
        self._helper._set_timezone(timezone, caller=caller)
        self._collect_event()

    # ------------------------ Email
    def add_email(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "add_email"
        self._helper._add_email(value, caller=caller)
        self._collect_event()

    def remove_email(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "remove_email"
        self._helper._remove_email(value, caller=caller)
        self._collect_event()

    # ------------------------ SMS
    def add_sms(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "add_sms"
        self._helper._add_sms(value, caller=caller)
        self._collect_event()

    def remove_sms(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "remove_sms"
        self._helper._remove_sms(value, caller=caller)
        self._collect_event()

    # ------------------------ Whatsapp
    def add_whatsapp(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "add_whatsapp"
        self._helper._add_whatsapp(value, caller=caller)
        self._collect_event()

    def remove_whatsapp(self, value: str) -> None:
        """

        :param value:
        :return:
        """
        caller = "remove_whatsapp"
        self._helper._remove_whatsapp(value, caller=caller)
        self._collect_event()

    # ------------------------ Androidpush
    def add_androidpush(self, value: str, provider: str | None = None, bundle_id: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :param bundle_id: Android package name
        :return:
        """
        caller = "add_androidpush"
        self._helper._add_androidpush(value, provider, bundle_id, caller=caller)
        self._collect_event()

    def remove_androidpush(self, value: str, provider: str | None = None, bundle_id: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :param bundle_id: Android package name
        :return:
        """
        caller = "remove_androidpush"
        self._helper._remove_androidpush(value, provider, bundle_id, caller=caller)
        self._collect_event()

    # ------------------------ Iospush [providers: apns]
    def add_iospush(self, value: str, provider: str | None = None, bundle_id: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :param bundle_id:
        :return:
        """
        caller = "add_iospush"
        self._helper._add_iospush(value, provider, bundle_id, caller=caller)
        self._collect_event()

    def remove_iospush(self, value: str, provider: str | None = None, bundle_id: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :param bundle_id:
        :return:
        """
        caller = "remove_iospush"
        self._helper._remove_iospush(value, provider, bundle_id, caller=caller)
        self._collect_event()

    # ------------------------ Webpush [providers: vapid]
    def add_webpush(self, value: dict[str, Any], provider: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :return:
        """
        caller = "add_webpush"
        self._helper._add_webpush(value, provider, caller=caller)
        self._collect_event()

    def remove_webpush(self, value: dict[str, Any], provider: str | None = None) -> None:
        """

        :param value:
        :param provider:
        :return:
        """
        caller = "remove_webpush"
        self._helper._remove_webpush(value, provider, caller=caller)
        self._collect_event()

    # ------------------------ Slack
    def add_slack(self, value: dict[str, Any]) -> None:
        """

        :param value:
        :return:
        """
        caller = "add_slack"
        self._helper._add_slack(value, caller=caller)
        self._collect_event()

    def remove_slack(self, value: dict[str, Any]) -> None:
        """

        :param value:
        :return:
        """
        caller = "remove_slack"
        self._helper._remove_slack(value, caller=caller)
        self._collect_event()

    # ------------------------ MS Teams
    def add_ms_teams(self, value: dict[str, Any]) -> None:
        """

        :param value:
        :return:
        """
        caller = "add_ms_teams"
        self._helper._add_ms_teams(value, caller=caller)
        self._collect_event()

    def remove_ms_teams(self, value: dict[str, Any]) -> None:
        """

        :param value:
        :return:
        """
        caller = "remove_ms_teams"
        self._helper._remove_ms_teams(value, caller=caller)
        self._collect_event()
