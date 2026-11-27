"""Errors meant for the user."""


class UserError(ValueError):
    """Something the user can fix: wrong input, a closed period, a missing setting …

    The text is translated and shown as it is (the API answers 422 ``{"message": …}``). Any other
    exception is a bug or a broken environment: the API answers 500 and logs it. A subclass of
    ``ValueError``, so code that catches ``ValueError`` keeps working.
    """
