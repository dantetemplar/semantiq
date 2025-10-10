import uuid
from datetime import datetime

from firebase_admin import firestore
from google.cloud.firestore_v1 import CollectionReference
from google.cloud.firestore_v1.document import DocumentReference

from src.data.models import Check, CriteriaSet, Issue


class CheckManager:
    def __init__(self, firestore_client: firestore.Client, user_id: str):
        self.firestore_client = firestore_client
        self.user_id = user_id

    def _get_user_checks(self) -> CollectionReference:
        """Get user's collection reference"""
        return self._get_user_doc().collection("checks")

    def _get_user_criteria(self) -> CollectionReference:
        """Get user's criteria collection reference"""
        return self._get_user_doc().collection("criteria")

    def _get_user_doc(self) -> DocumentReference:
        """Get user's document reference"""
        _ = self.firestore_client.collection("users").document(self.user_id)
        # create user if not exists
        if not _.get().exists:
            _.set({})
        return _

    def _check_to_dict(self, check: Check) -> dict:
        """Convert Check model to dictionary for Firestore"""
        return check.model_dump(mode="json")

    def _dict_to_check(self, data: dict) -> Check:
        """Convert Firestore dictionary to Check model"""
        return Check.model_validate(data)

    def get_checks(self) -> list[Check]:
        """Get all checks for a user"""
        checks = []
        checks_collection = self._get_user_checks()
        for doc in checks_collection.stream():
            data = doc.to_dict()
            data["id"] = doc.id
            checks.append(self._dict_to_check(data))
        return sorted(checks, key=lambda x: x.timestamp, reverse=True)

    def get_check(self, check_id: str) -> Check | None:
        """Get check by ID for a user"""
        checks_collection = self._get_user_checks()
        doc_ref = checks_collection.document(check_id)
        doc = doc_ref.get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        if data is None:
            return None
        data["id"] = doc.id
        return self._dict_to_check(data)

    def add_check(
        self, document_text: str, issues: list[Issue], review: str | None, document_name: str, criteria_id: str | None = None, accept: bool | None = None
    ) -> Check:
        """Add a new check result"""
        timestamp = datetime.now()
        check_id = str(uuid.uuid4())

        check = Check(
            id=check_id,
            name=f"{document_name} ({timestamp.strftime('%Y-%m-%d %H:%M')})",
            timestamp=timestamp,
            document_text=document_text,
            issues=[Issue.model_validate(issue, from_attributes=True) for issue in issues],
            review=review,
            document_name=document_name,
            criteria_id=criteria_id,
            accept=accept,
        )

        checks_collection = self._get_user_checks()
        doc_ref = checks_collection.document(check_id)
        doc_ref.set(self._check_to_dict(check))
        return check

    def update_check(self, check: Check) -> None:
        """Update an existing check"""
        checks_collection = self._get_user_checks()
        doc_ref = checks_collection.document(check.id)
        doc_ref.update(self._check_to_dict(check))

    def get_all_criteria(self, include_shared: bool = True) -> list[CriteriaSet]:
        """Get all criteria sets for a user (and shared from user 0000)"""
        criteria_list = []
        criteria_collection = self._get_user_criteria()
        for doc in criteria_collection.stream():
            data = doc.to_dict()
            data["id"] = doc.id
            criteria_list.append(CriteriaSet.model_validate(data))
        
        if include_shared and self.user_id != "0000":
            shared_collection = self.firestore_client.collection("users").document("0000").collection("criteria")
            for doc in shared_collection.stream():
                data = doc.to_dict()
                data["id"] = doc.id
                criteria_list.append(CriteriaSet.model_validate(data))
        
        def sort_key(criteria: CriteriaSet) -> tuple[int, int]:
            is_normative = int("нормативн" not in criteria.name.lower())
            return (is_normative, -int(criteria.timestamp.timestamp()))
        
        return sorted(criteria_list, key=sort_key)

    def get_criteria(self, criteria_id: str) -> CriteriaSet | None:
        """Get specific criteria set by ID (checks user's and shared collections)"""
        criteria_collection = self._get_user_criteria()
        doc_ref = criteria_collection.document(criteria_id)
        doc = doc_ref.get()
        
        if not doc.exists and self.user_id != "0000":
            shared_collection = self.firestore_client.collection("users").document("0000").collection("criteria")
            doc_ref = shared_collection.document(criteria_id)
            doc = doc_ref.get()
        
        if not doc.exists:
            return None
        data = doc.to_dict()
        if data is None:
            return None
        data["id"] = doc.id
        return CriteriaSet.model_validate(data)

    def add_criteria(self, name: str, file_id: str, filename: str, previous_response_id: str | None = None, response_text: str | None = None) -> CriteriaSet:
        """Add a new criteria set"""
        timestamp = datetime.now()
        criteria_id = str(uuid.uuid4())

        criteria = CriteriaSet(
            id=criteria_id,
            name=name,
            timestamp=timestamp,
            file_id=file_id,
            filename=filename,
            previous_response_id=previous_response_id,
            response_text=response_text,
        )

        criteria_collection = self._get_user_criteria()
        doc_ref = criteria_collection.document(criteria_id)
        doc_ref.set(criteria.model_dump(mode="json"))
        return criteria

    def update_criteria(self, criteria: CriteriaSet) -> None:
        """Update an existing criteria set"""
        criteria_collection = self._get_user_criteria()
        doc_ref = criteria_collection.document(criteria.id)
        doc_ref.update(criteria.model_dump(mode="json"))

    def delete_criteria(self, criteria_id: str) -> None:
        """Delete a criteria set"""
        criteria_collection = self._get_user_criteria()
        doc_ref = criteria_collection.document(criteria_id)
        doc_ref.delete()
