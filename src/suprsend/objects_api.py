from typing import TYPE_CHECKING, Any, cast, overload

from .exception import SuprsendAPIException, SuprsendValidationError
from .object_edit import ObjectEdit
from .utils import urlencode_path_param, urlencode_query

if TYPE_CHECKING:
    from .sdkinstance import Suprsend


class ObjectsApi:
    def __init__(self, config: "Suprsend") -> None:
        self.config = config
        self.list_url = "{}v1/object/".format(self.config.base_url)
        self.bulk_url = "{}v1/bulk/object/".format(self.config.base_url)

    def _validate_object_type(self, object_type: str) -> str:
        if not object_type or not isinstance(object_type, (str,)) or not object_type.strip():
            raise SuprsendValidationError("missing object_type")
        return object_type.strip()

    def _validate_object_id(self, object_id: str) -> str:
        if not object_id or not isinstance(object_id, (str,)) or not object_id.strip():
            raise SuprsendValidationError("missing object_id")
        return object_id.strip()

    def list(self, object_type: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
        object_type = self._validate_object_type(object_type)
        object_type_encoded = urlencode_path_param(object_type)
        encoded_options = urlencode_query(options or {})
        #
        url = "{}{}/{}".format(self.list_url, object_type_encoded, (f"?{encoded_options}" if encoded_options else ""))
        # ---
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def detail_url(self, object_type: str, object_id: str) -> str:
        object_type = self._validate_object_type(object_type)
        object_type_encoded = urlencode_path_param(object_type)
        # --
        object_id = self._validate_object_id(object_id)
        object_id_encoded = urlencode_path_param(object_id)
        # --
        url = f"{self.list_url}{object_type_encoded}/{object_id_encoded}/"
        return url

    def get(self, object_type: str, object_id: str) -> dict[str, Any]:
        url = self.detail_url(object_type, object_id)
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def upsert(self, object_type: str, object_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self.detail_url(object_type, object_id)
        payload = payload or {}
        resp = self.config.request("POST", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    @overload
    def edit(self, edit_ins_or_object_type: ObjectEdit) -> dict[str, Any]: ...

    @overload
    def edit(
        self,
        edit_ins_or_object_type: str,
        object_id: str,
        edit_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...

    def edit(
        self,
        edit_ins_or_object_type: ObjectEdit | str,
        object_id: str | None = None,
        edit_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if isinstance(edit_ins_or_object_type, ObjectEdit):
            edit_ins = edit_ins_or_object_type
            edit_ins.validate_body()
            payload = edit_ins.get_payload()
            url = self.detail_url(edit_ins.object_type, edit_ins.object_id)
        else:
            object_type = edit_ins_or_object_type
            payload = edit_payload or {}
            url = self.detail_url(object_type, object_id or "")
        # ---
        resp = self.config.request("PATCH", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def delete(self, object_type: str, object_id: str) -> dict[str, Any]:
        url = self.detail_url(object_type, object_id)
        resp = self.config.request("DELETE", url, "")
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return {"success": True, "status_code": resp.status_code}

    def bulk_delete(self, object_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        """
        payload: {"object_ids": ["id1", "id2"]}
        :param object_type:
        :param payload:
        :return:
        """
        object_type = self._validate_object_type(object_type)
        object_type_encoded = urlencode_path_param(object_type)
        url = "{}{}/".format(self.bulk_url, object_type_encoded)
        payload = payload or {}
        resp = self.config.request("DELETE", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return {"success": True, "status_code": resp.status_code}

    def get_subscriptions(
        self, object_type: str, object_id: str, options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        encoded_options = urlencode_query(options or {})
        _detail_url = self.detail_url(object_type, object_id)
        url = "{}subscription/{}".format(_detail_url, (f"?{encoded_options}" if encoded_options else ""))
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def create_subscriptions(self, object_type: str, object_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """
        payload: {
            "recipients": ["distinct_id1", {"object_type": "type1", "id": "id1"},],
            "properties": {"type": "admin"}
        }
        :param object_type:
        :param object_id:
        :param payload:
        :return:
        """
        _detail_url = self.detail_url(object_type, object_id)
        url = "{}subscription/".format(_detail_url)
        payload = payload or {}
        resp = self.config.request("POST", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def delete_subscriptions(self, object_type: str, object_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """
        payload: {
            "recipients": ["distinct_id1", {"object_type": "type1", "id": "id1"},]
        }
        :param object_type:
        :param object_id:
        :param payload:
        :return:
        """
        _detail_url = self.detail_url(object_type, object_id)
        url = "{}subscription/".format(_detail_url)
        payload = payload or {}
        resp = self.config.request("DELETE", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return {"success": True, "status_code": resp.status_code}

    def get_objects_subscribed_to(
        self, object_type: str, object_id: str, options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        encoded_options = urlencode_query(options or {})
        _detail_url = self.detail_url(object_type, object_id)
        url = "{}subscribed_to/object/{}".format(_detail_url, (f"?{encoded_options}" if encoded_options else ""))
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def get_edit_instance(self, object_type: str, object_id: str) -> ObjectEdit:
        object_type = self._validate_object_type(object_type)
        object_id = self._validate_object_id(object_id)
        return ObjectEdit(self.config, object_type, object_id)

    def get_full_preference(
        self, object_type: str, object_id: str, options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """
        options: {"tenant_id": "", "show_opt_out_channels": false, "tags": "", "locale": ""}
        """
        _detail_url = self.detail_url(object_type, object_id)
        encoded_options = urlencode_query(options or {})
        url = "{}preference/{}".format(_detail_url, (f"?{encoded_options}" if encoded_options else ""))
        # ----
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def update_global_channels_preference(
        self, object_type: str, object_id: str, payload: dict[str, Any], options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """
        PATCH /v1/object/{object_type}/{object_id}/preference/channel_preference/
        payload: {
            "channel_preferences": [
                {"channel": "email", "is_restricted": true},
                ...
            ]
        }
        options: {"tenant_id": ""}
        """
        _detail_url = self.detail_url(object_type, object_id)
        encoded_options = urlencode_query(options or {})
        url = "{}preference/channel_preference/{}".format(
            _detail_url, (f"?{encoded_options}" if encoded_options else "")
        )
        # ----
        payload = payload or {}
        resp = self.config.request("PATCH", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def get_category_preference(
        self, object_type: str, object_id: str, category: str, options: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """
        options: {"tenant_id": "", "show_opt_out_channels": false, "locale": ""}
        """
        if not category or not isinstance(category, (str,)) or not category.strip():
            raise SuprsendValidationError("missing category")
        category_encoded = urlencode_path_param(category.strip())
        encoded_options = urlencode_query(options or {})
        _detail_url = self.detail_url(object_type, object_id)
        url = "{}preference/category/{}/{}".format(
            _detail_url, category_encoded, (f"?{encoded_options}" if encoded_options else "")
        )
        # ----
        resp = self.config.request("GET", url, None)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())

    def update_category_preference(
        self,
        object_type: str,
        object_id: str,
        category: str,
        payload: dict[str, Any],
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        PATCH /v1/object/{object_type}/{object_id}/preference/category/{category}/
        payload: {"preference": "", "opt_out_channels": [], "digest_schedule": null, "properties": null/[]}
        options: {"tenant_id": "", "show_opt_out_channels": false, "locale": ""}
        """
        _detail_url = self.detail_url(object_type, object_id)
        category_encoded = urlencode_path_param(category)
        encoded_options = urlencode_query(options or {})
        url = "{}preference/category/{}/{}".format(
            _detail_url, category_encoded, (f"?{encoded_options}" if encoded_options else "")
        )
        # ----
        payload = payload or {}
        resp = self.config.request("PATCH", url, payload)
        if resp.status_code >= 400:
            raise SuprsendAPIException(resp)
        return cast(dict[str, Any], resp.json())
