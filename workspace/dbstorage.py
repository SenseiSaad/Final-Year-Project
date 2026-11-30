"""Store uploaded files in the database, for hosts with no writable disk (Vercel).

Documents here are small by design: a Vercel function accepts about 4.5 MB per request, and Neon's free plan holds
0.5 GB. For larger files use the S3 storage (DOCUTRUST_S3_BUCKET) or a normal disk.
"""

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    @staticmethod
    def _rows():
        from workspace.models import StoredFile

        return StoredFile.objects

    def _open(self, name, mode="rb"):
        return ContentFile(bytes(self._rows().get(name=name).content), name=name)

    def _save(self, name, content):
        content.seek(0)
        data = content.read()
        self._rows().update_or_create(name=name, defaults={"content": data, "size": len(data)})
        return name

    def delete(self, name):
        self._rows().filter(name=name).delete()

    def exists(self, name):
        return self._rows().filter(name=name).exists()

    def size(self, name):
        return self._rows().values_list("size", flat=True).get(name=name)

    def url(self, name):
        raise NotImplementedError("Files are served through the API, never by URL.")

    def listdir(self, path):
        prefix = path.rstrip("/") + "/" if path else ""
        names = self._rows().filter(name__startswith=prefix).values_list("name", flat=True)
        return [], [n[len(prefix):] for n in names]
