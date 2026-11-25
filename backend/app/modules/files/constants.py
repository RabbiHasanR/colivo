# Files (Phase 2, B37-B48): what each purpose allows, and how long links live.
from datetime import timedelta

MB = 1024 * 1024
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")
IMAGE_MAX_BYTES = 5 * MB
DOCUMENT_TYPES = ("application/pdf", *IMAGE_TYPES)
DOCUMENT_MAX_BYTES = 10 * MB
FILENAME_MAX = 200

# An upload link, a view link, and how long an unfinished upload is kept.
UPLOAD_LIFETIME = timedelta(minutes=10)
VIEW_LIFETIME = timedelta(minutes=5)
PENDING_LIFETIME = timedelta(hours=24)

IMAGES_ONLY = "Choose a JPEG, PNG or WebP image."
IMAGES_OR_PDF = "Choose a PDF, or a JPEG, PNG or WebP image."
FILE_TOO_BIG = "That file is too big; the most is {megabytes} MB."
NOT_YOURS_TO_UPLOAD = "Only the owner or a manager can upload this."
FILE_NOT_FOUND = "File not found."
NOT_YOUR_UPLOAD = "Only the person who started this upload can finish it."
NOT_UPLOADED = "The file hasn't arrived; upload it again."
UPLOAD_DIFFERS = "The file that arrived isn't the one chosen; upload it again."
FILE_NOT_FINISHED = "That file's upload isn't finished; upload it again."
FILE_FOR_SOMETHING_ELSE = "That file was uploaded for something else."
NOT_YOURS_TO_SEE = "Only the owner, managers and the member can see this."
