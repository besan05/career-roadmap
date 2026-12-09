"""Sign-up and login rules (R1, R1b, R2, R3)."""

from werkzeug.security import check_password_hash

from ..data import users
from ..data.invites import hash_invite_code

MIN_PASSWORD_LENGTH = 8

# Messages from design.md, screens 1 and 2.
CODE_UNKNOWN = ("This invite code doesn't exist. Check it with the person "
                "who invited you.")
CODE_USED = ("This invite code has already been used. Ask the person who "
             "invited you for a new one.")
EMAIL_TAKEN = "This email already has an account. Log in instead."
EMAIL_INVALID = "Enter a valid email, for example you@example.com."
PASSWORD_SHORT = "Use at least 8 characters."
CONSENT_MISSING = 'Tick "I agree" to continue.'
LOGIN_FAILED = ("Email or password is incorrect. If you forgot your "
                "password, ask the person who invited you.")


def sign_up(raw_email, password, invite_code, consented):
    """Create a student account.

    Returns (user_id, {}) on success, or (None, errors) where errors maps
    each field to its message. Every check runs on the server (rules.md 6).
    """
    errors = {}
    email = users.normalize_email(raw_email or "")
    if email is None:
        errors["email"] = EMAIL_INVALID
    # R1: passwords have at least 8 characters.
    if len(password or "") < MIN_PASSWORD_LENGTH:
        errors["password"] = PASSWORD_SHORT
    if not (invite_code or "").strip():
        errors["invite_code"] = CODE_UNKNOWN
    # R1b: no account without consent.
    if not consented:
        errors["consent"] = CONSENT_MISSING
    if email and "email" not in errors and users.email_is_taken(email):
        errors["email"] = EMAIL_TAKEN
    if errors:
        return None, errors

    try:
        user_id = users.create_student_with_invite(
            email, password, hash_invite_code(invite_code)
        )
    except users.InviteCodeUnknown:
        return None, {"invite_code": CODE_UNKNOWN}
    except users.InviteCodeUsed:
        return None, {"invite_code": CODE_USED}
    except users.EmailTaken:
        return None, {"email": EMAIL_TAKEN}
    return user_id, {}


def log_in(raw_email, password):
    """Return the user row if the email and password match, else None.

    R2: the caller shows one message that never says which was wrong.
    """
    email = users.normalize_email(raw_email or "")
    if email is None or not password:
        return None
    user = users.get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return None
    return user
