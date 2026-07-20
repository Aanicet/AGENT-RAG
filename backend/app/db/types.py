import enum

from sqlalchemy import Enum


def str_enum(enum_cls: type[enum.Enum], name: str, native_enum: bool = True, length: int = 20) -> Enum:
    """SQLAlchemy Enum bound to a str+Enum's *value* rather than its *name*.

    SQLAlchemy's Enum type stores the Python member's `.name` by default,
    which silently diverges from `.value` for enums like `ADMIN = "admin"`.
    """
    return Enum(
        enum_cls,
        name=name,
        native_enum=native_enum,
        length=length,
        validate_strings=True,
        values_callable=lambda cls: [member.value for member in cls],
    )
