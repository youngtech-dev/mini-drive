# ---------- IMPORTS ---------- #

from werkzeug.security import generate_password_hash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy import select
from nanoid import generate

from app.exceptions import (
    EmailTakenError,
    UserExistenceError,
    FolderExistenceError,
    FileTypeError,
    RootFolderNotFoundError,
    FileExistenceError,
    InvalidFolderMoveError,
    RootDeletionError,
    BadCredentialsError
)
from app.models import User, Folder, File
from app.config import Config
from app.extensions import db

# ---------- # ---------- # ---------- HELPER FUNCTIONS ---------- # ---------- # ---------- #

# ---------- GET ALL SUBFOLDERS RECURSIVELY ---------- #

def _get_all_subfolders_recursively(folder_id: str) -> list:
    """Recursively finds subfolders and returns their ids.

    Args:
        folder_id: The starting folder you want to search for.

    Returns:
        Ids: All the ids of folders that originate from this folder.
    """

    start_cte = db.session.query(
        Folder.id, Folder.parent_id
    ).where(Folder.id == folder_id).cte(name="folder_tree", recursive=True)

    folder_alias = db.aliased(Folder, name='f')
    recursive_cte = start_cte.union_all(
        db.session.query(
            folder_alias.id, folder_alias.parent_id
        ).join(start_cte, folder_alias.parent_id == start_cte.c.id)
    )
    id_tuples = db.session.query(recursive_cte.c.id).all()

    return [f_id for (f_id,) in id_tuples]

# ---------- # ---------- # ---------- CREATE FUNCTIONS ---------- # ---------- # ---------- #

# ---------- CREATE USER ---------- #

def create_user(email: str, password: str, is_admin: bool = False) -> User:
    """Creates a user in the database.

    Args:
        email: The user's email address.
        password: The user's password.
        is_admin: Pass True if this is an admin account.

    Returns:
        User: The new user ORM object.

    Raises:
        EmailTakenError: If a user with that email already exists.
    """

    normalized_email = email.strip().lower()
    hashed_pw = generate_password_hash(password)

    new_user = User(
        email=normalized_email, # noqa
        password_hash=hashed_pw, # noqa
        is_admin=is_admin,
    )

    root_folder = Folder(
        foldername="root",
        is_root=True
    )

    new_user.folders.append(root_folder)

    db.session.add(new_user)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise EmailTakenError()

    return new_user

# ---------- CREATE FOLDER ---------- #

def create_folder(folder_name: str, user_id: str, parent_id: str) -> Folder:
    """Creates a folder in the database.

    Args:
        folder_name: The name for the folder.
        user_id: The user's id.
        parent_id: The folder the created folder will be in.

    Returns:
        Folder: The new folder ORM object.

    Raises:
        UserExistenceError: If a user with the given user id doesn't exist.
        FolderExistenceError: If the parent id provided doesn't exist, or it belongs to another user.
    """

    user = db.session.get(User, user_id)
    if not user:
        raise UserExistenceError()

    folder = db.session.execute(db.select(Folder).filter_by(id=parent_id, user_id=user_id)).scalar()
    if not folder:
        raise FolderExistenceError("The parent folder does not exist.")

    new_folder = Folder(
        foldername=folder_name,
        user_id=user_id,
        parent_id=parent_id
    )
    db.session.add(new_folder)
    db.session.commit()

    return new_folder


# ---------- CREATE FILE ---------- #

def create_file(file_name: str, file_extension: str, user_id: str, folder_id: str) -> File:
    """Creates a file in the database.

    Args:
        file_name: The name of the file that is being created.
        file_extension: The file type E.g. "pdf".
        user_id: The user id of the user creating the file.
        folder_id: The folder id of the folder the file is in.

    Returns:
        File: The new file ORM object.

    Raises:
        UserExistenceError: If a user with the given user id doesn't exist.
        FolderExistenceError: If the parent id provided doesn't exist, or it belongs to another user.
        FileTypeError: If the given file name has a file type that is not allowed.
    """

    user = db.session.get(User, user_id)
    if not user:
        raise UserExistenceError()

    if f".{file_extension}" not in Config.ALLOWED_EXTENSIONS:
        raise FileTypeError()

    folder = db.session.execute(db.select(Folder).filter_by(id=folder_id, user_id=user_id)).scalar()
    if not folder:
        raise FolderExistenceError()


    stored_name = f"{generate(alphabet=Config.NANOID_ALPHABET, size=Config.NANOID_SIZE)}.{file_extension}"

    new_file = File(
        filename=file_name,
        stored_name=stored_name,
        extension=file_extension,
        user_id=user_id,
        folder_id=folder_id
    )

    try:
        db.session.add(new_file)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return new_file

# ---------- # ---------- # ---------- READ FUNCTIONS ---------- # ---------- # ---------- #

# ---------- GET USER WITH ID ---------- #

def get_user_with_id(user_id: str) -> User:
    """Get a User object from the database with a user's id.

    Args:
        user_id: The user id to retrieve the user object.

    Returns:
        User: The user ORM object.

    Raises:
        UserExistenceError: If a user with the given user id doesn't exist.
    """

    user = db.session.get(User, user_id)
    if not user:
        raise UserExistenceError()

    return user

# ---------- GET USER WITH EMAIL ---------- #

def get_user_with_email(email: str) -> User:
    """Get a User object from the database with an email.

    Args:
        email: The user's email to retrieve the user object.

    Returns:
        User: The user ORM object.

    Raises:
        UserExistenceError: If a user with the given user id doesn't exist.
    """

    user = db.session.execute(db.select(User).filter_by(email=email)).scalar()
    if not user:
        raise BadCredentialsError()

    return user

# ---------- GET ALL USERS ---------- #

def get_all_users() -> list:
    """Gets all users from the database.

    Returns:
        list: The user ORM objects.
    """

    stmt = select(User).order_by(User.email)
    users = db.session.scalars(stmt).all()

    return list(users)

# ---------- GET USER ROOT CONTENT ---------- #

def get_user_root_content(user_id: str) -> Folder:
    """Gets a user's root folder from the database.

    Args:
        user_id: The user id to retrieve the root folder.

    Returns:
        Folder: The user's root folder.

    Raises:
        RootFolderNotFoundError: If the user's root folder cannot be found.
    """

    stmt = select(Folder).where(Folder.user_id == user_id, Folder.is_root.is_(True))
    root = db.session.scalars(stmt).first()

    if not root:
        raise RootFolderNotFoundError()

    return root

# ---------- GET FOLDER WITH ID ---------- #

def get_folder_with_id(folder_id: str) -> Folder:
    """Gets a folder from the database.

    Args:
        folder_id: The folder id to retrieve the folder.

    Returns:
        Folder: The folder ORM object.

    Raises:
        FolderExistenceError: If the folder doesn't exist.
    """

    stmt = (select(Folder).where(Folder.id == folder_id).order_by(Folder.foldername)
            .options(selectinload(Folder.subfolders), selectinload(Folder.files)))
    folder = db.session.scalar(stmt)

    if not folder:
        raise FolderExistenceError()

    return folder

# ---------- GET FILE WITH ID ---------- #

def get_file_with_id(file_id: str) -> File:
    """Gets a file from the database.

    Args:
        file_id: The file id to retrieve the file.

    Returns:
        File: The file ORM object.

    Raises:
        FileExistenceError: If the file doesn't exist.
    """

    stmt = (select(File).where(File.id == file_id).order_by(File.filename))
    file = db.session.scalar(stmt)

    if not file:
        raise FileExistenceError()

    return file

# ---------- GET FOLDER BREADCRUMBS ---------- #

def get_folder_breadcrumbs(folder_id: str) -> list:
    """Gets a folders breadcrumbs and returns a list.

    Args:
        folder_id: The folder id that you want to get the breadcrumbs for.

    Returns:
        BreadCrumbs: The list of breadcrumbs. (e.g. [["id", "root"], ["id", "projects"]])

    Raises:
        FolderExistenceError: If the folder doesn't exist.
    """

    folder = db.session.get(Folder, folder_id)

    if not folder:
        raise FolderExistenceError()

    start_cte = db.session.query(
        Folder.id, Folder.foldername, Folder.parent_id
    ).where(Folder.id == folder_id).cte(name="breadcrumb_tree", recursive=True)

    folder_alias = db.aliased(Folder, name="f")
    recursive_cte = start_cte.union_all(
        db.session.query(
            folder_alias.id, folder_alias.foldername, folder_alias.parent_id
        ).join(start_cte, folder_alias.id == start_cte.c.parent_id)
    )

    raw_breadcrumbs = db.session.query(
        recursive_cte.c.id,
        recursive_cte.c.foldername
    ).all()

    breadcrumb_list = [list(crumb) for crumb in raw_breadcrumbs][::-1]

    return breadcrumb_list

# ---------- # ---------- # ---------- UPDATE FUNCTIONS ---------- # ---------- # ---------- #

# ---------- UPDATE USER EMAIL ---------- #

def update_user_email(user_id: str, new_email: str) -> User:
    """Updates a users email in the database.

    Args:
        user_id: The user id of the user you want to update.
        new_email: The new email that you want to change it to.

    Returns:
        The users orm object.
    """

    user = db.session.get(User, user_id)
    if not user:
        raise UserExistenceError()

    if user.email == new_email:
        return user

    normalized_email = new_email.strip().lower()
    existing = db.session.execute(
        db.select(User).filter_by(email=normalized_email)
    ).scalar()
    if existing:
        raise EmailTakenError()

    user.email = normalized_email
    db.session.commit()

    return user

# ---------- UPDATE USER PASSWORD ---------- #

def update_user_password(user_id: str, new_password: str) -> User:
    """Updates a users password in the database.

    Args:
        user_id: The user id of the user you want to update.
        new_password: The new password that you want to change it to.

    Returns:
        The users orm object.
    """

    user = db.session.get(User, user_id)
    if not user:
        raise UserExistenceError()

    hashed_pw = generate_password_hash(new_password)

    user.password_hash = hashed_pw
    db.session.commit()

    return user

# ---------- RENAME FOLDER ---------- #

def rename_folder(folder_id: str, new_name: str, user_id:str) -> Folder:
    """Updates a folder name in the database.

    Args:
        folder_id: The folder id of the folder you want to update.
        new_name: The new name for the folder.
        user_id: The user id, used to validate the folder belongs to the user.

    Returns:
        Folder: The folder that just got updated.

    Raises:
        FolderExistenceError: If the folder doesn't exist, or it belongs to another user.
    """

    folder = db.session.execute(db.select(Folder)
                                .filter_by(id=folder_id, user_id=user_id)).scalar()

    if not folder:
        raise FolderExistenceError()

    folder.foldername = new_name
    db.session.commit()

    return folder

# ---------- RENAME FILE ---------- #

def rename_file(file_id: str, new_name: str, user_id:str) -> File:
    """Updates a file name in the database.

    Args:
        file_id: The file id of the file you want to update.
        new_name: The new name for the file without the extension E.g. "poem".
        user_id: The user id, used to validate the file belongs to the user.

    Returns:
        File: The file that just got updated.

    Raises:
        FileExistenceError: If the file doesn't exist, or it belongs to another user.
    """

    file = db.session.execute(db.select(File)
                              .filter_by(id=file_id, user_id=user_id)).scalar()

    if not file:
        raise FileExistenceError()

    file.filename = new_name
    db.session.commit()

    return file

# ---------- MOVE FOLDER ---------- #

def move_folder_location(folder_id: str, new_parent_id, user_id: str) -> Folder:
    """Updates a folders location in the database.

    Args:
        folder_id: The id of the folder that you want to move.
        new_parent_id: The folder id that you want to move this folder to.
        user_id: The user id, used to validate the file belongs to the user.

    Returns:
        Folder: The folder that just got updated.

    Raises:
        FolderExistenceError: If the folder/new_parent_id doesn't exist, or they belong to another user.
        InvalidFolderMoveError: If the folder is being moved into an invalid location or the root folder is trying to be moved.
    """

    folder = db.session.execute(db.select(Folder)
                                .filter_by(id=folder_id, user_id=user_id)).scalar()

    if not folder:
        raise FolderExistenceError()

    if folder.is_root:
        raise InvalidFolderMoveError("The system root folder cannot be moved.")

    new_parent = db.session.execute(db.select(Folder)
                                    .filter_by(id=new_parent_id, user_id=user_id)).scalar()

    if not new_parent:
        raise FolderExistenceError("The parent folder does not exist.")

    if folder_id == new_parent_id:
        raise InvalidFolderMoveError()

    forbidden_parent_ids = set(_get_all_subfolders_recursively(folder_id))

    if new_parent_id in forbidden_parent_ids:
        raise InvalidFolderMoveError()

    folder.parent_id = new_parent_id
    db.session.commit()

    return folder

# ---------- MOVE FILE ---------- #

def move_file_location(file_id: str, new_parent_id: str, user_id: str) -> File:
    """Updates a files location in the database.

    Args:
        file_id: The id of the file that you want to move.
        new_parent_id: The folder id that you want to move the file to.
        user_id: The user id, used to validate the file belongs to the user.

    Returns:
        File: The file that just got updated.

    Raises:
        FileExistenceError: If the file/new_parent_id doesn't exist, or they belong to another user.
        FolderExistenceError: If the parent folder doesn't exist.
    """

    file = db.session.execute(db.select(File)
                                .filter_by(id=file_id, user_id=user_id)).scalar()

    if not file:
        raise FileExistenceError()

    new_parent = db.session.execute(db.select(Folder)
                                    .filter_by(id=new_parent_id, user_id=user_id)).scalar()

    if not new_parent:
        raise FolderExistenceError("The parent folder does not exist.")

    file.folder_id = new_parent_id
    db.session.commit()

    return file

# ---------- # ---------- # ---------- DELETE FUNCTIONS ---------- # ---------- # ---------- #

# ---------- DELETE FOLDER ---------- #

def delete_folder(folder_id: str, user_id: str) -> list:
    """Deletes a folder from the database and returns a list of stored file names to be deleted.

    Args:
        folder_id: The id of the folder you want to delete.
        user_id: The user id, used to validate the folder belongs to the user.

    Returns:
        StoredNames: A list of file stored names that need to be deleted.

    Raises:
        FolderExistenceError: If the folder doesn't exist, or it belongs to another user.
    """

    folder = db.session.execute(db.select(Folder).filter_by(id=folder_id, user_id=user_id)).scalar()

    if not folder:
        raise FolderExistenceError()

    if folder.is_root:
        raise RootDeletionError()

    all_folder_ids = _get_all_subfolders_recursively(folder_id=folder_id)

    file_stmt = select(File.stored_name).where(File.folder_id.in_(all_folder_ids))
    files_to_delete_from_disk = list(db.session.scalars(file_stmt).all())

    db.session.delete(folder)
    db.session.commit()

    return files_to_delete_from_disk

# ---------- DELETE FILE ---------- #

def delete_file(file_id: str, user_id: str) -> str:
    """Deletes a file from the database and returns the files stored name to be deleted.

    Args:
        file_id: The id of the file you want to delete.
        user_id: The user id, used to validate the file belongs to the user.

    Returns:
        StoredName: The stored name that needs to be deleted.

    Raises:
        FileExistenceError: If the file doesn't exist, or it belongs to another user.
    """

    file = db.session.execute(db.select(File).filter_by(id=file_id, user_id=user_id)).scalar()

    if not file:
        raise FileExistenceError()

    stored_name = file.stored_name
    db.session.delete(file)
    db.session.commit()

    return stored_name

# ---------- DELETE USER ---------- #

def delete_user(user_id: str) -> list:
    """Deletes a user from the database and returns a list of stored file names to be deleted

    Args:
        user_id: The id of the user you want to delete.

    Returns:
        StoredNames: A list of file stored names that need to be deleted.

    Raises:
        UserExistenceError: If a user with the given user id doesn't exist.
    """

    user = db.session.get(User, user_id)

    if not user:
        raise UserExistenceError()

    file_stmt = db.select(File.stored_name).where(File.user_id == user_id)
    files_to_delete_from_disk = list(db.session.scalars(file_stmt).all())

    db.session.delete(user)
    db.session.commit()

    return files_to_delete_from_disk
