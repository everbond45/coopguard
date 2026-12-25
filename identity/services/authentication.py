from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from identity.models import User


class AuthenticationService:
    @staticmethod
    @transaction.atomic
    def create_user(*, username: str, email: str, password: str) -> User:
        if not username.strip():
            raise ValidationError("Username is required")
        validate_password(password)
        user = User(username=username.strip(), email=email.strip().lower(), is_active=True)
        user.set_password(password)
        user.full_clean()
        user.save()
        return user

    @staticmethod
    def authenticate(*, username: str, password: str, request=None) -> User | None:
        user = authenticate(request=request, username=username, password=password)
        if user is None:
            return None
        if not user.is_active:
            return None
        update_last_login(None, user)
        return user

    @staticmethod
    def deactivate(user: User) -> User:
        user.is_active = False
        user.save(update_fields=("is_active",))
        return user

    @staticmethod
    def activate(user: User) -> User:
        user.is_active = True
        user.save(update_fields=("is_active",))
        return user

    @staticmethod
    def change_password(user: User, *, old_password: str, new_password: str) -> User:
        if not user.check_password(old_password):
            raise ValidationError("The current password is incorrect")
        validate_password(new_password, user)
        user.set_password(new_password)
        user.save(update_fields=("password",))
        return user

    @staticmethod
    def login(request, user: User) -> None:
        if not user.is_active:
            raise ValidationError("Inactive users cannot establish sessions")
        login(request, user)

    @staticmethod
    def logout(request) -> None:
        logout(request)

    @staticmethod
    def issue_password_reset_token(user: User) -> str:
        if not user.is_active:
            raise ValidationError("Inactive users cannot reset passwords")
        return PasswordResetTokenGenerator().make_token(user)

    @staticmethod
    def reset_password(user: User, *, token: str, new_password: str) -> User:
        if not PasswordResetTokenGenerator().check_token(user, token):
            raise ValidationError("The password reset token is invalid or expired")
        validate_password(new_password, user)
        user.set_password(new_password)
        user.save(update_fields=("password",))
        return user
