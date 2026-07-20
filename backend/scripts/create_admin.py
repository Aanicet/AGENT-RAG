"""Bootstrap the first administrator account.

Usage:
    python scripts/create_admin.py --email admin@ceiba.local --password ChangeMe123! --name "Admin Ceiba"
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Create (or promote) an administrator user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="Administrateur")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == args.email).one_or_none()
        if existing is not None:
            existing.role = UserRole.ADMIN
            existing.is_active = True
            existing.hashed_password = hash_password(args.password)
            db.commit()
            print(f"Existing user '{args.email}' promoted to administrator.")
            return

        admin = User(
            email=args.email,
            full_name=args.name,
            hashed_password=hash_password(args.password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Administrator '{args.email}' created successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
