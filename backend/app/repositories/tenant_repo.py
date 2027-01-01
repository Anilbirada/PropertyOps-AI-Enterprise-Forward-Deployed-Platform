from typing import Generic, Optional, Type, TypeVar
from sqlalchemy.orm import Query, Session

T = TypeVar("T")


class TenantRepository(Generic[T]):
    """Base repository enforcing strict organization_id tenant isolation on every query."""

    def __init__(self, db: Session, model: Type[T], organization_id: int):
        self.db = db
        self.model = model
        self.organization_id = organization_id

    def base_query(self) -> Query:
        return self.db.query(self.model).filter(self.model.organization_id == self.organization_id)

    def get_by_id(self, entity_id: int) -> Optional[T]:
        return self.base_query().filter(self.model.id == entity_id).first()

    def count(self) -> int:
        return self.base_query().count()

    def delete(self, instance: T) -> None:
        self.db.delete(instance)
