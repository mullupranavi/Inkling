"""Give an existing account admin rights:  python -m app.make_admin you@students.amrita.edu"""
import sys

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import User


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.make_admin <email>")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == sys.argv[1].lower()))
        if not user:
            sys.exit("No account with that email. Sign up on the website first.")
        user.role = "admin"
        db.commit()
        print(f"{user.name} is now an admin.")


if __name__ == "__main__":
    main()
