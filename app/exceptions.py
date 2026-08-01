# ---------- ERRORS ---------- #

class CRUDError(Exception):
    """Base exception for all CRUD-related errors."""

    default_message = "An unexpected database error occurred."
    status_code = 500  # Internal Server Error fallback

    def __init__(self, message=None, status_code=None):

        self.message = message or self.default_message
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)

class EmailTakenError(CRUDError):
    """Raised when an email already exists in the database."""

    default_message = "This email address is already registered."
    status_code = 409  # Conflict

class UserExistenceError(CRUDError):
    """Raised when a user doesn't exist."""

    default_message = "The specified user could not be found."
    status_code = 404  # Not Found

class BadCredentialsError(CRUDError):
    """Raised when a user inputs bad credentials."""

    default_message = "The provided login credentials are incorrect."
    status_code = 401 # Unauthorized

class FolderExistenceError(CRUDError):
    """Raised when a folder doesn't exist."""

    default_message = "The requested folder does not exist."
    status_code = 404  # Not Found

class RootFolderNotFoundError(CRUDError):
    """Raised when a root folder can't be found for a specific user."""

    default_message = "The user's root folder is missing."
    status_code = 404  # Not Found

class FileExistenceError(CRUDError):
    """Raised when a file doesn't exist."""

    default_message = "The requested file could not be found."
    status_code = 404  # Not Found

class FileTypeError(CRUDError):
    """Raised when a file type is not allowed."""

    default_message = "This file extension type is not allowed."
    status_code = 400  # Bad Request

class InvalidFolderMoveError(CRUDError):
    """Raised when a user attempts to move a folder into an invalid location."""

    default_message = "Cannot move folder to the destination provided."
    status_code = 400  # Bad Request

class RootDeletionError(CRUDError):
    """Raised when a root folder is trying to be deleted."""

    default_message = "Cannot delete a root folder."
    status_code = 400

class AdminOnly(CRUDError):
    """Raised when a non admin tries to access an admin only privilege."""

    default_message = "This is an admin privilege only."
    status_code = 403

class MissingFileError(CRUDError):
    """Raised when a file part isn't sent in the request."""

    default_message = "No file part found in the multi-part request headers."
    status_code = 400

class NoFileNameError(CRUDError):
    """Raise when a file isn't selected to be sent in the request."""

    default_message = "No file was selected for upload."
    status_code = 400
