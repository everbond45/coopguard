# Identity

The identity package owns the global Django authentication user. It is not cooperative-owned and does not confer membership or cooperative permissions.

Phase 2 provides:

- UUID-based custom Django user.
- Account activation/deactivation.
- Password validation and change/reset tokens.
- Django session login/logout integration.
- Authentication services that keep password handling outside domain modules.

MFA and external identity providers are intentionally outside the initial implementation.
