# ---------- IMPORTS ---------- #

import os
from pathlib import Path

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    redirect,
    url_for,
    current_app,
    send_from_directory,
    Response
)
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
    unset_jwt_cookies,
    set_access_cookies
)
from werkzeug.security import check_password_hash

from app.crud import (
    get_user_with_email,
    create_folder,
    get_folder_breadcrumbs,
    create_file,
    get_file_with_id,
    get_user_root_content,
    get_folder_with_id,
    move_folder_location,
    move_file_location,
    rename_folder,
    rename_file,
    delete_folder,
    delete_file,
    delete_user,
    get_user_with_id,
    create_user,
    get_all_users,
    update_user_email,
    update_user_password
)
from app.exceptions import (
    BadCredentialsError,
    AdminOnly,
    FolderExistenceError,
    MissingFileError,
    NoFileNameError,
    FileExistenceError
)
from app.models import DeletionTask
from app import jwt, db

# ---------- CREATE BLUEPRINT ---------- #

main = Blueprint("main", __name__)

# ---------- JWT ---------- #

@jwt.unauthorized_loader
def handle_unauthorized_cookie(error_string):

    current_app.logger.info(
        f"Error: Unauthorized | "
        f"message: {error_string} | "
        f"Method: {request.method} | "
        f"Path: {request.path} | "
        f"Status code: 401 | "
        f"IP: {request.remote_addr}"
    )

    return jsonify({
        "error": "Unauthorized",
        "message": "You must be logged in to access this resource.",
        "redirect_url": url_for("main.login")
    }), 401

@jwt.expired_token_loader
def handle_expired_cookie(error_string):

    current_app.logger.info(
        f"Error: Unauthorized | "
        f"message: {error_string} | "
        f"Method: {request.method} | "
        f"Path: {request.path} | "
        f"Status code: 401 | "
        f"IP: {request.remote_addr}"
    )

    return jsonify({
        "error": "Unauthorized",
        "message": "Your login session has expired.",
        "redirect_url": url_for("main.login")
    }), 401


# ---------- # ---------- # ---------- ROUTES ---------- # ---------- # ---------- #

# ---------- WEB PAGES ---------- #

@main.route("/")
def index():
    return redirect(url_for("main.login")), 302

@main.route("/login")
def login():
    return render_template("login.html"), 200

@main.route("/app")
@jwt_required()
def app():
    user_id = get_jwt_identity()
    user = get_user_with_id(user_id=user_id)

    return render_template("app.html", is_admin=user.is_admin), 200

@main.route("/admin")
@jwt_required()
def admin_dashboard():

    user_id = get_jwt_identity()

    user = get_user_with_id(user_id=user_id)

    if not user.is_admin:
        return redirect(url_for("main.app"))

    return render_template("admin-dashboard.html"), 200

# ---------- API AUTH ---------- #

@main.route("/api/login", methods=["POST"])
def api_login():

    data = request.get_json() or {}
    email = data.get("email")
    password = data.get("password")

    user = get_user_with_email(email=email)

    if not user or not check_password_hash(user.password_hash, password):
        raise BadCredentialsError()

    token = create_access_token(identity=user.id)

    response = jsonify({"redirect_url": url_for("main.app")})

    set_access_cookies(response, token)

    return response, 200

@main.route("/api/logout", methods=["POST"])
@jwt_required()
def api_logout():

    response = jsonify({"redirect_url": url_for("main.index")})
    unset_jwt_cookies(response)
    return response, 200

# ---------- API CREATE ---------- #

@main.route("/api/user/create", methods=["POST"])
@jwt_required()
def api_create_account():

    user_id = get_jwt_identity()
    user = get_user_with_id(user_id=user_id)

    if not user.is_admin:
        raise AdminOnly()

    data = request.get_json() or {}
    email = data.get("email")
    password = data.get("password")

    create_user(email=email, password=password)

    current_app.logger.info(f"Admin {user_id} successfully created a new account for {email}.")

    return Response(status=204)

@main.route("/api/folder/create", methods=["POST"])
@jwt_required()
def api_create_folder():

    data = request.get_json() or {}
    folder_name = data.get("folder_name")
    parent_id = data.get("parent_id")
    user_id = get_jwt_identity()

    folder_object = create_folder(folder_name=folder_name, user_id=user_id, parent_id=parent_id)
    breadcrumbs = get_folder_breadcrumbs(folder_object.id)

    folder = {
        "id": folder_object.id,
        "folder_name": folder_object.foldername,
        "is_root": False,
        "breadcrumbs": breadcrumbs,
        "sub_folders": [],
        "files": [],
    }

    current_app.logger.info(f"User {user_id} created new folder: {folder_object.id} ({folder_object.foldername}).")

    return jsonify(folder), 201

@main.route("/api/file/upload", methods=["POST"])
@jwt_required()
def api_upload_file():

    parent_id = request.form.get("parent_id")
    user_id = get_jwt_identity()

    if 'file' not in request.files:
        raise MissingFileError()

    uploaded_file = request.files["file"]

    if uploaded_file.filename == "":
        raise NoFileNameError()

    name, extension = os.path.splitext(uploaded_file.filename)
    extension = extension.lstrip(".")

    file_object = create_file(file_name=name, file_extension=extension, user_id=user_id, folder_id=parent_id)

    upload_directory = current_app.config["UPLOAD_FOLDER"]
    file_path = os.path.join(upload_directory, file_object.stored_name)
    uploaded_file.save(file_path)

    file = {
        "id": file_object.id,
        "file_name": f"{name}.{extension}",
        "created_at": file_object.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "view_url": url_for("main.api_view", file_id=file_object.id),
        "download_url": url_for("main.api_download", file_id=file_object.id),
    }

    current_app.logger.info(f"User {user_id} uploaded file: {file_object.id} ({name}.{extension}).")

    return jsonify(file), 201

# ---------- API READ ---------- #

@main.route("/api/users")
@jwt_required()
def api_get_users():

    user_id = get_jwt_identity()
    user = get_user_with_id(user_id=user_id)

    if not user.is_admin:
        raise AdminOnly()

    users = get_all_users()

    return jsonify([
        {
            "id": user_record.id,
            "email": user_record.email
        }
        for user_record in users
    ]), 200

@main.route("/api/logs")
@jwt_required()
def api_get_logs():

    user_id = get_jwt_identity()
    user = get_user_with_id(user_id=user_id)

    if not user.is_admin:
        raise AdminOnly()

    current_app.logger.info(f"Admin {user_id} requested logs.")

    log_file = Path(current_app.root_path).parent / "logs" / "app.log"

    with log_file.open("r", encoding="utf-8") as handle:
        log_lines = [line.rstrip("\n") for line in handle]

    return jsonify(log_lines), 200

@main.route("/api/root")
@jwt_required()
def api_get_root():

    user_id = get_jwt_identity()

    root_folder_object = get_user_root_content(user_id=user_id)

    sub_folders = [{"id": folder.id, "folder_name": folder.foldername} for folder in root_folder_object.subfolders]
    files = [
        {
            "id": file.id,
            "file_name": f"{file.filename}.{file.extension}",
            "created_at": file.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "view_url": url_for("main.api_view", file_id=file.id),
            "download_url": url_for("main.api_download", file_id=file.id),
        }
        for file in root_folder_object.files
    ]

    folder = {
        "id": root_folder_object.id,
        "folder_name": root_folder_object.foldername,
        "is_root": True,
        "breadcrumbs": [[root_folder_object.id, root_folder_object.foldername]],
        "sub_folders": sub_folders,
        "files": files,
    }

    return jsonify(folder), 200

@main.route("/api/folder/<folder_id>")
@jwt_required()
def api_get_folder(folder_id):

    user_id = get_jwt_identity()

    folder_object = get_folder_with_id(folder_id=folder_id)

    if folder_object.user_id != user_id:
        raise FolderExistenceError()

    breadcrumbs = get_folder_breadcrumbs(folder_object.id)
    sub_folders = [{"id": folder.id, "folder_name": folder.foldername} for folder in folder_object.subfolders]
    files = [
        {
            "id": file.id,
            "file_name": f"{file.filename}.{file.extension}",
            "created_at": file.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "view_url": url_for("main.api_view", file_id=file.id),
            "download_url": url_for("main.api_download", file_id=file.id),
        }
        for file in folder_object.files
    ]

    folder = {
        "id": folder_object.id,
        "folder_name": folder_object.foldername,
        "is_root": folder_object.is_root,
        "breadcrumbs": breadcrumbs,
        "sub_folders": sub_folders,
        "files": files,
    }

    return jsonify(folder), 200

@main.route("/api/file-view/<file_id>")
@jwt_required()
def api_view(file_id):

    user_id = get_jwt_identity()
    file_object = get_file_with_id(file_id=file_id)

    if file_object.user_id != user_id:
        raise FileExistenceError()

    upload_directory = current_app.config["UPLOAD_FOLDER"]

    current_app.logger.info(f"User {user_id} viewed file {file_id}.")

    return send_from_directory(
        upload_directory,
        file_object.stored_name,
        as_attachment=False,
        download_name=f"{file_object.filename}.{file_object.extension}"
    ), 200


@main.route("/api/file-download/<file_id>")
@jwt_required()
def api_download(file_id):

    user_id = get_jwt_identity()
    file_object = get_file_with_id(file_id=file_id)

    if file_object.user_id != user_id:
        raise FileExistenceError()

    upload_directory = current_app.config["UPLOAD_FOLDER"]

    current_app.logger.info(f"User {user_id} downloaded file {file_id}.")

    return send_from_directory(
        upload_directory,
        file_object.stored_name,
        as_attachment=True,
        download_name=f"{file_object.filename}.{file_object.extension}"
    ), 200

# ---------- API UPDATE ---------- #

@main.route("/api/user/email", methods=["PATCH"])
@jwt_required()
def api_update_user_email():

    user_id = get_jwt_identity()
    data = request.get_json() or {}
    new_email = data.get("new_email")

    update_user_email(user_id=user_id, new_email=new_email)

    current_app.logger.info(f"User {user_id} changed their email to {new_email}.")

    return Response(status=204)


@main.route("/api/user/password", methods=["PATCH"])
@jwt_required()
def api_update_user_password():

    user_id = get_jwt_identity()
    data = request.get_json() or {}
    old_password = data.get("old_password")
    new_password = data.get("new_password")

    user = get_user_with_id(user_id=user_id)

    if not check_password_hash(user.password_hash, old_password):
        raise BadCredentialsError(message="Incorrect password.")

    update_user_password(user_id=user_id, new_password=new_password)

    current_app.logger.info(f"User {user_id} successfully changed their password.")

    return Response(status=204)

@main.route("/api/folder/move/<folder_id>", methods=["PATCH"])
@jwt_required()
def api_move_folder(folder_id):

    data = request.get_json() or {}
    new_parent_id = data.get("new_parent_id")
    user_id = get_jwt_identity()

    folder_object = move_folder_location(folder_id=folder_id, new_parent_id=new_parent_id, user_id=user_id)

    breadcrumbs = get_folder_breadcrumbs(folder_object.id)
    sub_folders = [{"id": folder.id, "folder_name": folder.foldername} for folder in folder_object.subfolders]
    files = [
        {
            "id": file.id,
            "file_name": f"{file.filename}.{file.extension}",
            "created_at": file.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "view_url": url_for("main.api_view", file_id=file.id),
            "download_url": url_for("main.api_download", file_id=file.id),
        }
        for file in folder_object.files
    ]

    folder = {
        "id": folder_object.id,
        "folder_name": folder_object.foldername,
        "is_root": False,
        "breadcrumbs": breadcrumbs,
        "sub_folders": sub_folders,
        "files": files,
    }

    current_app.logger.info(f"User {user_id} moved folder {folder_id} to new parent folder {new_parent_id}.")

    return jsonify(folder), 200

@main.route("/api/file/move/<file_id>", methods=["PATCH"])
@jwt_required()
def api_move_file(file_id):

    data = request.get_json() or {}
    new_parent_id = data.get("new_parent_id")
    user_id = get_jwt_identity()

    file_object = move_file_location(file_id=file_id, new_parent_id=new_parent_id, user_id=user_id)

    file = {
        "id": file_object.id,
        "file_name": f"{file_object.filename}.{file_object.extension}",
        "created_at": file_object.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "view_url": url_for("main.api_view", file_id=file_object.id),
        "download_url": url_for("main.api_download", file_id=file_object.id),
    }

    current_app.logger.info(f"User {user_id} moved file {file_id} to new parent folder {new_parent_id}.")

    return jsonify(file), 200

@main.route("/api/folder/rename/<folder_id>", methods=["PATCH"])
@jwt_required()
def api_rename_folder(folder_id):

    data = request.get_json() or {}
    new_name = data.get("new_folder_name")
    user_id = get_jwt_identity()

    folder_object = rename_folder(folder_id=folder_id, new_name=new_name, user_id=user_id)

    breadcrumbs = get_folder_breadcrumbs(folder_object.id)
    sub_folders = [{"id": folder.id, "folder_name": folder.foldername} for folder in folder_object.subfolders]
    files = [
        {
            "id": file.id,
            "file_name": f"{file.filename}.{file.extension}",
            "created_at": file.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "view_url": url_for("main.api_view", file_id=file.id),
            "download_url": url_for("main.api_download", file_id=file.id),
        }
        for file in folder_object.files
    ]

    folder = {
        "id": folder_object.id,
        "folder_name": folder_object.foldername,
        "is_root": folder_object.is_root,
        "breadcrumbs": breadcrumbs,
        "sub_folders": sub_folders,
        "files": files,
    }

    current_app.logger.info(f"User {user_id} renamed folder {folder_id} to {new_name}.")

    return jsonify(folder), 200

@main.route("/api/file/rename/<file_id>", methods=["PATCH"])
@jwt_required()
def api_rename_file(file_id):

    data = request.get_json() or {}
    new_name = data.get("new_file_name")
    user_id = get_jwt_identity()

    file_object = rename_file(file_id=file_id, new_name=new_name, user_id=user_id)

    file = {
        "id": file_object.id,
        "file_name": f"{file_object.filename}.{file_object.extension}",
        "created_at": file_object.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "view_url": url_for("main.api_view", file_id=file_object.id),
        "download_url": url_for("main.api_download", file_id=file_object.id),
    }

    current_app.logger.info(f"User {user_id} renamed file {file_id} to {new_name}.")

    return jsonify(file), 200

# ---------- API DELETE ---------- #

@main.route("/api/user/delete", methods=["DELETE"])
@jwt_required()
def api_delete_user():

    user_id = get_jwt_identity()
    files_to_delete = delete_user(user_id=user_id)

    for file in files_to_delete:
        new_task = DeletionTask(file=file, status="pending")
        db.session.add(new_task)
    
    db.session.commit()

    response = jsonify({"redirect_url": url_for("main.index")})
    unset_jwt_cookies(response)

    x = len(files_to_delete)
    current_app.logger.info(f"User {user_id} successfully deleted their entire account and queued {x} files for deletion.")

    return response, 200

@main.route("/api/folder/delete/<folder_id>", methods=["DELETE"])
@jwt_required()
def api_delete_folder(folder_id):

    user_id = get_jwt_identity()

    files_to_delete = delete_folder(folder_id=folder_id, user_id=user_id)

    for file in files_to_delete:
        new_task = DeletionTask(file=file, status="pending")
        db.session.add(new_task)
    
    db.session.commit()

    x = len(files_to_delete)
    current_app.logger.info(f"User {user_id} deleted folder {folder_id} and queued {x} child files for deletion.")

    return Response(status=204)

@main.route("/api/file/delete/<file_id>", methods=["DELETE"])
@jwt_required()
def api_delete_file(file_id):

    user_id = get_jwt_identity()

    file_to_delete = delete_file(file_id=file_id, user_id=user_id)

    new_task = DeletionTask(file=file_to_delete, status="pending")
    db.session.add(new_task)
    db.session.commit()

    current_app.logger.info(f"User {user_id} deleted file {file_id} and added it to the deletion queue.")

    return Response(status=204)
