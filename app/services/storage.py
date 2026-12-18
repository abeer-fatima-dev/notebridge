"""
Storage service abstraction for local and Azure Blob Storage.

Supports two modes via STORAGE_MODE environment variable:
- 'local': Files saved to local filesystem (development)
- 'azure': Files saved to Azure Blob Storage (production)
"""
import os
import logging
from flask import current_app
from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)


def save_file(file, user_id, subject_id, filename):
    """
    Save uploaded file to storage.

    Args:
        file: FileStorage object from request.files
        user_id: Current user ID
        subject_id: Subject ID
        filename: Original filename

    Returns:
        tuple: (blob_path, saved_filename)
    """
    if current_app.config['STORAGE_MODE'] == 'azure':
        return _save_azure(file, user_id, subject_id, filename)
    else:
        return _save_local(file, user_id, subject_id, filename)


def _save_local(file, user_id, subject_id, filename):
    """Save file to local filesystem."""
    # Create user/subject directory structure
    upload_folder = current_app.config['UPLOAD_FOLDER']
    user_folder = os.path.join(upload_folder, f'user_{user_id}', f'subject_{subject_id}')
    os.makedirs(user_folder, exist_ok=True)

    # Secure filename and save
    safe_filename = secure_filename(filename)
    file_path = os.path.join(user_folder, safe_filename)
    file.save(file_path)

    # Return relative path for database storage
    blob_path = os.path.join(f'user_{user_id}', f'subject_{subject_id}', safe_filename)
    return blob_path, safe_filename


def _save_azure(file, user_id, subject_id, filename):
    """Save file to Azure Blob Storage."""
    from azure.storage.blob import BlobServiceClient, ContentSettings
    from azure.core.exceptions import AzureError

    connection_string = current_app.config['AZURE_STORAGE_CONNECTION_STRING']
    container_name = current_app.config['AZURE_STORAGE_CONTAINER']

    if not connection_string:
        raise ValueError('AZURE_STORAGE_CONNECTION_STRING not configured')

    try:
        # Create blob service client
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        container_client = blob_service_client.get_container_client(container_name)

        # Ensure container exists
        try:
            container_client.create_container()
        except AzureError:
            # Container may already exist
            pass

        # Secure filename and create blob path
        safe_filename = secure_filename(filename)
        blob_path = f'user_{user_id}/subject_{subject_id}/{safe_filename}'

        # Get blob client
        blob_client = container_client.get_blob_client(blob_path)

        # Determine content type
        content_type = _get_content_type(safe_filename)

        # Upload file
        file.seek(0)
        blob_client.upload_blob(
            file,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type)
        )

        logger.info(f'Uploaded to Azure: {blob_path}')
        return blob_path, safe_filename

    except AzureError as e:
        logger.error(f'Azure upload failed: {e}')
        raise
    except Exception as e:
        logger.error(f'Unexpected error during Azure upload: {e}')
        raise


def get_file_path(blob_path):
    """
    Get local filesystem path for a blob_path (local mode only).

    Args:
        blob_path: Relative path stored in database

    Returns:
        Full local filesystem path

    Raises:
        NotImplementedError: If STORAGE_MODE is 'azure' (use download_file instead)
    """
    if current_app.config['STORAGE_MODE'] == 'azure':
        raise NotImplementedError(
            'get_file_path() not available in Azure mode. '
            'Use download_file() or get_azure_blob_client() instead.'
        )

    return os.path.join(current_app.config['UPLOAD_FOLDER'], blob_path)


def get_azure_blob_client(blob_path):
    """
    Get Azure blob client for a given blob_path (Azure mode only).

    Args:
        blob_path: Blob path stored in database

    Returns:
        BlobClient instance for reading/downloading
    """
    if current_app.config['STORAGE_MODE'] != 'azure':
        raise NotImplementedError('get_azure_blob_client() only available in Azure mode')

    from azure.storage.blob import BlobServiceClient
    from azure.core.exceptions import AzureError

    connection_string = current_app.config['AZURE_STORAGE_CONNECTION_STRING']
    container_name = current_app.config['AZURE_STORAGE_CONTAINER']

    if not connection_string:
        raise ValueError('AZURE_STORAGE_CONNECTION_STRING not configured')

    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_client = blob_service_client.get_container_client(container_name)
    return container_client.get_blob_client(blob_path)


def download_file(blob_path, destination_path=None):
    """
    Download a file from storage to local path.

    Args:
        blob_path: Blob path stored in database
        destination_path: Local path to save file (optional, returns bytes if not provided)

    Returns:
        bytes if destination_path is None, else True on success
    """
    if current_app.config['STORAGE_MODE'] == 'azure':
        return _download_azure(blob_path, destination_path)
    else:
        return _download_local(blob_path, destination_path)


def _download_local(blob_path, destination_path=None):
    """Download file from local storage."""
    file_path = get_file_path(blob_path)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f'File not found: {file_path}')

    if destination_path:
        # Copy to destination
        import shutil
        shutil.copy2(file_path, destination_path)
        return True
    else:
        # Return file bytes
        with open(file_path, 'rb') as f:
            return f.read()


def _download_azure(blob_path, destination_path=None):
    """Download file from Azure Blob Storage."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        blob_client = get_azure_blob_client(blob_path)

        if destination_path:
            # Download to file
            with open(destination_path, 'wb') as f:
                download_stream = blob_client.download_blob()
                f.write(download_stream.readall())
            return True
        else:
            # Return bytes
            download_stream = blob_client.download_blob()
            return download_stream.readall()

    except ResourceNotFoundError:
        raise FileNotFoundError(f'Blob not found in Azure: {blob_path}')
    except Exception as e:
        logger.error(f'Azure download failed for {blob_path}: {e}')
        raise


def delete_file(blob_path):
    """Delete a file from storage."""
    if current_app.config['STORAGE_MODE'] == 'azure':
        return _delete_azure(blob_path)
    else:
        return _delete_local(blob_path)


def _delete_local(blob_path):
    """Delete file from local filesystem."""
    file_path = get_file_path(blob_path)
    if os.path.exists(file_path):
        os.remove(file_path)
        return True
    return False


def _delete_azure(blob_path):
    """Delete file from Azure Blob Storage."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        blob_client = get_azure_blob_client(blob_path)
        blob_client.delete_blob()
        logger.info(f'Deleted from Azure: {blob_path}')
        return True
    except ResourceNotFoundError:
        logger.warning(f'Blob not found for deletion: {blob_path}')
        return False
    except Exception as e:
        logger.error(f'Azure delete failed for {blob_path}: {e}')
        raise


def file_exists(blob_path):
    """Check if file exists in storage."""
    if current_app.config['STORAGE_MODE'] == 'azure':
        return _file_exists_azure(blob_path)
    else:
        return _file_exists_local(blob_path)


def _file_exists_local(blob_path):
    """Check if file exists in local filesystem."""
    file_path = get_file_path(blob_path)
    return os.path.exists(file_path)


def _file_exists_azure(blob_path):
    """Check if file exists in Azure Blob Storage."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        blob_client = get_azure_blob_client(blob_path)
        blob_client.get_blob_properties()
        return True
    except ResourceNotFoundError:
        return False
    except Exception as e:
        logger.error(f'Azure exists check failed for {blob_path}: {e}')
        return False


def _get_content_type(filename):
    """Determine content type from filename."""
    ext = filename.lower().split('.')[-1] if '.' in filename else ''
    content_types = {
        'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'txt': 'text/plain',
    }
    return content_types.get(ext, 'application/octet-stream')


def get_storage_info():
    """
    Get storage configuration info for debugging.

    Returns:
        dict with storage mode and relevant config
    """
    mode = current_app.config['STORAGE_MODE']
    info = {'mode': mode}

    if mode == 'local':
        info['upload_folder'] = current_app.config['UPLOAD_FOLDER']
    elif mode == 'azure':
        info['container'] = current_app.config['AZURE_STORAGE_CONTAINER']
        info['connection_string_configured'] = bool(current_app.config['AZURE_STORAGE_CONNECTION_STRING'])

    return info