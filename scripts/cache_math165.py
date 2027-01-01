"""Cache selected CROHME-derived JPEG streams without extracting archive paths."""
from pathlib import Path
import subprocess
import zipfile
import hashlib
import os
import tempfile
import shutil

RAW = Path(__file__).resolve().parents[1]/"data/raw/math165"
XAI_SHA = "ccf716cb44a9e3af79e9c5986c148372b40ae2772c296901b75cbfd2af01d113"


def cache():
    destination = RAW/"selected.zip"
    if destination.is_file():
        return destination
    exe = shutil.which("unrar") or os.path.join(os.environ.get("ProgramFiles", "C:/Program Files"), "WinRAR", "UnRAR.exe")
    if hashlib.sha256((RAW/"xai.zip").read_bytes()).hexdigest() != XAI_SHA:
        raise ValueError("Unexpected Xai Nano mirror file")
    with tempfile.TemporaryDirectory(dir=RAW) as tmp:
        rar = Path(tmp)/"data.rar"
        with zipfile.ZipFile(RAW/"xai.zip") as z, rar.open("wb") as out, z.open("data.rar") as src:
            shutil.copyfileobj(src, out)
        labels = "e d f i j k b l p q u v w ( ) ! , sin cos tan log lim lt gt".split()
        masks = ["extracted_images\\" + k + "\\*.jpg" for k in labels]
        names = subprocess.check_output([exe, "lb", str(rar), *masks]).decode("ascii").splitlines()
        raw = subprocess.check_output([exe, "p", "-inul", str(rar), *masks])
        chunks = raw.split(b"\xff\xd9")
        assert chunks[-1] == b"" and len(chunks) == len(names)+1
        with zipfile.ZipFile(Path(tmp)/"selected.zip","w") as out:
            for name, blob in zip(names, chunks[:-1],strict=True):
                parts = name.replace("\\","/").split("/")
                assert len(parts)==3 and parts[1] in labels and blob.startswith(b"\xff\xd8")
                out.writestr("/".join(parts), blob+b"\xff\xd9")
        (Path(tmp)/"selected.zip").replace(destination)
    return destination


if __name__ == "__main__":
    print(cache())
