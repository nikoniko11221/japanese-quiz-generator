from pathlib import Path

from database import libraries
from database import connection as db


def suggest_name(filename):
    taken = {row.name for row in libraries.all_libraries()}
    base = Path(filename).stem.strip() or "新词库"
    name = base
    index = 2
    while name in taken:
        name = f"{base}（{index}）"
        index += 1
    return name


def checked_name(name):
    name = name.strip()
    if not name:
        raise ValueError("词库名称不能为空。")
    if len(name) > 100:
        raise ValueError("词库名称最多 100 个字符。")
    return name


def create_from_pdf(preview, filename, name):
    name = checked_name(name)
    if not preview.words:
        raise ValueError("没有可导入的词条。")
    with libraries.new_library(name, Path(filename).name) as key:
        with db.transaction() as session:
            categories = {}
            for word, data in preview.words.items():
                assigned = []
                for group in preview.groups[word]:
                    if group not in categories:
                        categories[group] = db.save_category(session, None, group)
                    assigned.append(categories[group])
                db.save_word(session, None, data, assigned)
    return key, len(preview.words)


def rename(key, name):
    libraries.update_library(key, name=checked_name(name))


def archive(key, archived=True):
    libraries.update_library(key, archived=archived)
