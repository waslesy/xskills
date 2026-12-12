from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]
for source in (root/"local-resources").iterdir():
    if source.is_dir():
        shutil.copytree(source, root/".cache"/source.name, dirs_exist_ok=True)
print("Local tokenizer and build resources restored.")
