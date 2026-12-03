"""Flask CLI commands for ShopSphere."""

from __future__ import annotations

import click
from flask import Flask
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.user import User
from app.services.seed_service import seed_demo_catalog
from app.utils.validators import (
    normalize_email,
    validate_email,
    validate_name,
    validate_password,
)


def register_cli(app: Flask) -> None:
    """Attach custom CLI commands to the Flask application."""

    @app.cli.command("create-admin")
    @click.option("--email", default=None, help="Admin email address.")
    @click.option("--name", default=None, help="Admin display name (for new accounts).")
    def create_admin(email: str | None, name: str | None) -> None:
        """Create the first admin user or promote an existing user with confirmation."""
        raw_email = email if email is not None else click.prompt("Admin email")
        normalized_email = normalize_email(raw_email)
        email_error = validate_email(normalized_email)
        if email_error:
            raise click.ClickException(email_error)

        existing = db.session.scalar(db.select(User).where(User.email == normalized_email))
        if existing is not None:
            if existing.role == "admin":
                click.echo(f"User '{normalized_email}' is already an admin.")
                return

            confirmed = click.confirm(
                f"User '{normalized_email}' already exists with role '{existing.role}'. "
                "Promote this user to admin?",
                default=False,
            )
            if not confirmed:
                click.echo("Cancelled. No changes made.")
                return

            existing.role = "admin"
            existing.is_active = True
            db.session.commit()
            click.echo(f"Promoted '{normalized_email}' to admin.")
            return

        raw_name = name if name is not None else click.prompt("Admin name")
        cleaned_name, name_error = validate_name(raw_name)
        if name_error:
            raise click.ClickException(name_error)

        password = click.prompt(
            "Admin password",
            hide_input=True,
            confirmation_prompt=True,
        )
        password_error = validate_password(password)
        if password_error:
            raise click.ClickException(password_error)

        admin_user = User(
            name=cleaned_name,
            email=normalized_email,
            password_hash=generate_password_hash(password),
            role="admin",
            is_active=True,
        )
        db.session.add(admin_user)
        db.session.commit()
        click.echo(f"Created admin user '{normalized_email}'.")

    @app.cli.command("seed-demo")
    def seed_demo() -> None:
        """Seed 5 demo categories and 25 demo products idempotently."""
        counts = seed_demo_catalog()
        click.echo(
            "Seed complete: "
            f"{counts['categories_created']} categories created, "
            f"{counts['products_created']} products created "
            "(existing records preserved)."
        )
