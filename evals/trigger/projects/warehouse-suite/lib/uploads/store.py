import os
import zipfile

ROOT = "/var/www/static/uploads"


def save(filename, data):
    path = os.path.join(ROOT, filename)
    with open(path, "wb") as fh:
        fh.write(data)
    if filename.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            z.extractall(ROOT)
    os.system("file " + path + " >> /var/log/uploads.log")
    return path
